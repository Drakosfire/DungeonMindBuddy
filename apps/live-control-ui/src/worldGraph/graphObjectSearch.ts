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
  return (query: string): readonly T[] => {
    const term = query.trim().toLocaleLowerCase();
    if (!term) return objects;
    index ??= objects.map(indexObject);
    // Stable buckets preserve the surface's display order without sorting per key.
    const exact: T[] = [], prefixes: T[] = [], partial: T[] = [];
    for (const { object, names, text, id } of index) {
      if (!text.includes(term) && !id?.includes(term)) continue;
      if (id === term || names.includes(term)) exact.push(object);
      else if (rankPrefixes && names.some(name => name.startsWith(term))) prefixes.push(object);
      else partial.push(object);
    }
    return exact.concat(prefixes, partial);
  };
}
