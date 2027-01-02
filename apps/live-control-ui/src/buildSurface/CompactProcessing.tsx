import {type ReactNode} from "react";
import type {WorkspaceDocumentRecord} from "../api/types";

import {useDocumentReceipts} from "./useDocumentReceipts";
import {ReceiptMenu} from "./BuildProcessingReceipt";
import {BuildProcessing} from "./BuildProcessing";

type Basis = {worldId:string; documentId:string; revision:number; digest:string};

export function CompactProcessing(props:Basis & {documents?: WorkspaceDocumentRecord[] | null; loadPageInventory?: () => void}) {
  const {worldId,documentId,revision,digest} = props;
  const result = useDocumentReceipts(worldId,documentId,revision,digest,true);
  return <BuildProcessing {...props} result={result}/>;
}

export function LegacyReceipt(props:Basis & {children:ReactNode; pending:boolean; dirty:boolean}) {
  const {worldId,documentId,revision,digest} = props;
  const result = useDocumentReceipts(worldId,documentId,revision,digest,true);
  return <ReceiptMenu {...props} result={result} label={props.pending ? "Saved request" : undefined}>
    <p>Earlier page · Existing processing settings apply.</p>
    {props.children}
  </ReceiptMenu>;
}
