import { deferredComponent } from "../ui/deferredComponent";

export const BuildPdfPreview = deferredComponent(
  () => import("./BuildPdfPreview").then(module => ({ default: module.BuildPdfPreview })),
  "PDF preview",
  { reloadAfterLoadFailure: false, fallbackActions: props => props.toolbarControls },
);

export const BuildPdfStatblockReview = deferredComponent(
  () => import("./BuildPdfStatblockReview").then(module => ({ default: module.BuildPdfStatblockReview })),
  "PDF statblock review",
  { reloadAfterLoadFailure: true },
);
