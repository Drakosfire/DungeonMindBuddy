import {type ReactNode, useLayoutEffect, useRef, useState} from 'react';

export type SheetPosition = {section: string; offset: number};

function sectionId(item: HTMLElement | null) {
  return item?.dataset.mechanicKind === 'spellcasting' ? 'Spells' : item?.textContent ?? '';
}

const labels: Record<string, string> = {
  trait: 'Traits', action: 'Actions', 'bonus action': 'Bonus', reaction: 'Reactions',
  'legendary action': 'Legendary', 'lair action': 'Lair actions', 'regional effect': 'Regional',
};

export function CombatSheetNavigation({actor, positions, children}: {
  children: ReactNode;
  actor: string;
  positions: Map<string, SheetPosition>;
}) {
  const nav = useRef<HTMLElement>(null);
  const [sections, setSections] = useState<HTMLElement[] | null>(null);
  const target = useRef<{heading: HTMLElement; top: number} | null>(null);
  const [active, setActive] = useState('');

  // The exact sheet renderer loads lazily. Only index cards actually rendered.
  useLayoutEffect(() => {
    const host = nav.current!.parentElement!;
    const read = () => {
      const headings = Array.from(host.querySelectorAll<HTMLElement>('.statblock-campaign-card__heading, [data-mechanic-kind="spellcasting"]'));
      if (headings.length || host.querySelector(".statblock-renderer--campaign h3")) {
        observer.disconnect();
        const firstSpell = headings.find(item => item.dataset.mechanicKind === 'spellcasting');
        setSections(headings.filter(item => item.dataset.mechanicKind !== 'spellcasting' || item === firstSpell));
      }
    };
    const observer = new MutationObserver(read);
    observer.observe(host, {childList: true, subtree: true});
    read();
    return () => observer.disconnect();
  }, []);

  function jump(section: HTMLElement | null, offset = 0) {
    const bar = nav.current!;
    const host = bar.parentElement!;
    host.scrollTop = section ? host.scrollTop + section.getBoundingClientRect().top -
      bar.getBoundingClientRect().bottom + offset : offset;
    // The last card may be too short to reach the sticky bar.
    target.current = section ? {heading: section, top: host.scrollTop} : null;
    const title = sectionId(section);
    positions.set(actor, {section: title, offset});
    setActive(title);
  }

  useLayoutEffect(() => {
    if (!sections) return;
    const bar = nav.current!;
    const host = bar.parentElement!;
    const track = () => {
      if (target.current?.top === host.scrollTop) return;
      target.current = null;
      const edge = bar.getBoundingClientRect().bottom;
      const current = sections.filter(item => item.getBoundingClientRect().top <= edge + 1).at(-1);
      const section = sectionId(current ?? null);
      positions.set(actor, {section, offset: current ? edge - current.getBoundingClientRect().top : host.scrollTop});
      setActive(section);
    };
    const saved = positions.get(actor);
    jump(sections.find(item => sectionId(item) === saved?.section) ?? null, saved?.offset);
    host.addEventListener('scroll', track);
    return () => host.removeEventListener('scroll', track);
  }, [actor, positions, sections]);

  return <nav ref={nav} className="combat-sheet-nav" aria-label="Statblock sections">
    <span className="combat-sheet-controls">{children}</span>
    {[null, ...(sections ?? [])].map(item => {
      const title = sectionId(item);
      return <button type="button" key={title} aria-current={active === title ? 'location' : undefined}
        onClick={() => jump(item)}>{item ? labels[title] ?? title : 'Overview'}</button>;
    })}
  </nav>;
}
