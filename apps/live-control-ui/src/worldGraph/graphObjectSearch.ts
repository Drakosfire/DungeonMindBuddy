type SearchFields = {
  names: readonly string[];
  text: string;
  exactId?: string;
};

/** One immutable snapshot per search. Empty queries need no normalized index. */
export function createGraphObjectSearch<T>(
  objects: readonly T[],
  fields: (object: T) => SearchFields,
  rankPrefixes = false,
) {
  function indexObject(object: T) {
    const { names, text, exactId } = fields(object);
    return {
      object,
      names: names.map(name => name.trim().toLocaleLowerCase()),
      text: text.toLocaleLowerCase(),
      id: exactId?.toLocaleLowerCase(),
    };
  }
  let index: ReturnType<typeof indexObject>[] | undefined;
  // Keep only one narrowing step, in original order. A former exact match
  // can become a partial match when a longer query matches a different alias.
  let previous: { term: string; matches: ReturnType<typeof indexObject>[] } | undefined;
  return (query: string): readonly T[] => {
    const term = query.trim().toLocaleLowerCase();
    if (!term) {
      previous = undefined;
      return objects;
    }
    index ??= objects.map(indexObject);
    const candidates = previous && term.includes(previous.term) ? previous.matches : index;
    const matches: typeof index = [];
    // Stable buckets preserve the surface's display order without sorting per key.
    const exact: T[] = [], prefixes: T[] = [], partial: T[] = [];
    for (const entry of candidates) {
      const { object, names, text, id } = entry;
      if (!text.includes(term) && !id?.includes(term)) continue;
      matches.push(entry);
      if (id === term || names.includes(term)) exact.push(object);
      else if (rankPrefixes && names.some(name => name.startsWith(term))) prefixes.push(object);
      else partial.push(object);
    }
    previous = { term, matches };
    return exact.concat(prefixes, partial);
  };
}
