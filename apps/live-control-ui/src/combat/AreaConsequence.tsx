import historical from './priorAreaReceipts.json';
import catalog from './saveCatalog.json';

export type ObjectEffect={condition:string;requires:string[];exclude:string[]};

export function AreaConsequence({effect}:{effect:ObjectEffect}){
  const {condition,requires,exclude}=effect;
  const subjects=requires.join(' and ');
  return <p className="area-consequence" role="status">
    <strong>At the table · </strong>
    {subjects.charAt(0).toUpperCase()+subjects.slice(1)} objects in the area start {condition} unless {exclude.join(' or ')}.
  </p>;
}

export function SavedAreaConsequence({artifact}:{artifact?:string}){
  const effect=catalog.rows.find(row=>row.program===artifact)?.save.area_effect
    ?? historical.find(row=>row.program===artifact)?.effect;
  return effect?<AreaConsequence effect={effect}/>:null;
}
