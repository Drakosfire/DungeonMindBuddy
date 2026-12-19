// Installed in the isolated Playwright context only. Never retain draft contents.
function installEffects() {
  const events = [];
  const original = Storage.prototype.setItem;
  function setItem(key, value) {
    if (this === sessionStorage && typeof key === "string" &&
        key.startsWith("dmb:plan-proposal-review:v1:")) {
      let operation = "cache";
      if (key.endsWith(":command")) {
        operation = "unknown";
        try {
          const command = JSON.parse(value).command;
          if (typeof command.operation === "string") operation = command.operation;
        } catch { /* preserve the unknown attempt */ }
      }
      events.push({kind:"review",operation,action:key.split(":")[4]});
    }
    return Reflect.apply(original,this,arguments);
  }
  Storage.prototype.setItem = setItem;
  const editors = () => Array.from(document.querySelectorAll(".world-plan-visual-editor .ProseMirror"))
    .filter(node => !node.closest(".surface-page-proposal,.surface-proposal-review") && node.editor);
  let editor, previous;
  function watch() {
    const nodes = editors();
    if (nodes.length !== 1) throw new Error("Expected one Adventure editor");
    editor = nodes[0].editor;
    previous = editor.state.doc;
    editor.on("beforeTransaction",({transaction,nextState}) => {
      if (transaction.docChanged || !previous.eq(nextState.doc)) events.push({kind:"document"});
      previous = nextState.doc;
    });
    editor.on("destroy",() => events.push({kind:"detached"}));
  }
  function drain() {
    const nodes = editors();
    const complete = Boolean(editor && nodes.length===1 && nodes[0].editor===editor &&
      !editor.isDestroyed && editor.state.doc.eq(previous) && Storage.prototype.setItem===setItem &&
      !events.some(e=>e.kind==="detached"));
    return {complete,events:events.splice(0)};
  }
  Object.defineProperty(window,"__twmEffects",{value:Object.freeze({watch,drain})});
}
module.exports = {installEffects};
