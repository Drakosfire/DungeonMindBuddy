import pytest
from evals.conversation_first.releases import git, prepare


def commit(repo, files):
    for f, value in files.items():
        path = repo / f
        if value is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)
    git(repo, "add", ".")
    git(
        repo,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=test@localhost",
        "commit",
        "-qm",
        "test",
    )
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def releases(tmp_path):
    repo = tmp_path / "source"
    repo.mkdir()
    git(repo, "init", "-q")
    left = commit(
        repo,
        {
            "apps/file": "old",
            "evals/test": "old",
            "evals/removed": "x",
            "evals/text.md": "old",
            "evals/think_with_me/run": "old",
            "evals/twm_slices.py": "old",
        },
    )
    right = commit(
        repo,
        {
            "apps/file": "new",
            "evals/test": "new",
            "evals/removed": None,
            "evals/text.md": "new",
        },
    )
    harness = commit(
        repo,
        {
            "apps/file": "ignore",
            "evals/test": "ignore",
            "evals/think_with_me/run": "harness",
            "evals/twm_slices.py": "harness",
        },
    )
    (repo / "apps/file").write_text("uncommitted")
    return repo, left, right, harness


def test_repeatable(tmp_path, releases):
    repo, left, right, harness = releases
    lab = tmp_path / "lab"
    pins = prepare(repo, lab, left, right, harness)
    assert pins == prepare(repo, tmp_path / "other", left, right, harness)
    assert set(pins) == {"control", "candidate", "supplemental"}
    for arm, pin in pins.items():
        d = lab / (arm + "-src")
        assert git(d, "rev-parse", "HEAD") == pin
        assert git(d, "rev-parse", "HEAD^") == (left if arm == "control" else right)
        assert (d / "apps/file").read_text() == ("old" if arm == "control" else "new")
        assert (d / "evals/test").read_text() == "new"
        assert (d / "evals/text.md").read_text() == (
            "old" if arm == "control" else "new"
        )
        assert not (d / "evals/removed").exists()
        assert (d / "evals/think_with_me/run").read_text() == "harness"
        assert (d / "evals/twm_slices.py").read_text() == (
            "old" if arm == "supplemental" else "harness"
        )
    with pytest.raises(FileExistsError):
        prepare(repo, lab, left, right, harness)


@pytest.mark.parametrize("mode", ["same", "backwards", "branch", "blob"])
def test_invalid(tmp_path, releases, mode):
    repo, left, right, harness = releases
    a, b = {
        "same": (left, left),
        "backwards": (right, left),
        "branch": ("HEAD", right),
        "blob": (git(repo, "rev-parse", "HEAD:apps/file"), right),
    }[mode]
    with pytest.raises(ValueError):
        prepare(repo, tmp_path / "lab", a, b, harness)


def test_ignore_git_overrides(tmp_path, releases, monkeypatch):
    repo, left, right, harness = releases
    git(repo, "add", "apps/file")
    source = repo / ".git" / "index"
    original = source.read_bytes()
    monkeypatch.setenv("GIT_INDEX_FILE", str(source))
    monkeypatch.setenv("GIT_DIR", str(repo / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(repo))
    prepare(repo, tmp_path / "lab", left, right, harness)
    assert source.read_bytes() == original
    assert (repo / "apps/file").read_text() == "uncommitted"


def test_private_snapshots_remain_verifiable(tmp_path, releases):
    repo, left, right, harness = releases
    final = commit(repo, {"apps/file": "later"})
    reference = commit(repo, {"apps/file": "reference"})
    lab = tmp_path / "lab"
    prepare(repo, lab, left, final, harness, reference=reference)
    repo.rename(tmp_path / "unavailable")
    for arm in ("control", "candidate", "supplemental"):
        d = lab / (arm + "-src")
        assert git(d, "merge-base", left, final) == left
        assert git(d, "show", reference + ":apps/file") == "reference"
        assert git(d, "show", "HEAD:apps/file") == (
            "old" if arm == "control" else "later"
        )
        assert git(d, "status", "--porcelain") == ""


def test_prebaseline_branch_boundary(tmp_path, releases):
    repo, fork, baseline, harness = releases
    commit(repo, {"scratch": "preserve fixture edit"})
    git(repo, "checkout", "-q", "--detach", fork)
    side = commit(repo, {"feature": "work"})
    git(repo, "checkout", "-q", "--detach", harness)
    git(
        repo,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=test@localhost",
        "merge",
        "-q",
        "--no-edit",
        side,
    )
    merged = git(repo, "rev-parse", "HEAD")
    lab = tmp_path / "lab"
    prepare(repo, lab, baseline, merged, harness)
    repo.rename(tmp_path / "unavailable")
    child = lab / "candidate-src"
    assert git(child, "merge-base", baseline, merged) == baseline
    assert fork in git(child, "rev-list", merged).splitlines()
