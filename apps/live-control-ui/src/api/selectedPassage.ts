export type SelectedPassage = Readonly<{title:string; text:string}>;

// The World discussion excerpt contract counts Unicode code points.
export function isSelectedPassage(value:unknown):value is SelectedPassage {
  if (!value || typeof value !== "object" || !("text" in value) || !("title" in value)) return false;
  const {text,title}=value;
  return typeof text==="string" && !!text.trim() && [...text].length<=4000
    && typeof title==="string" && [...title].length<=512
    && !text.includes("\0") && !title.includes("\0")
    && !/[\uD800-\uDFFF]/u.test(text) && !/[\uD800-\uDFFF]/u.test(title);
}
