import {Node} from '@tiptap/core';
import type {DOMOutputSpec} from '@tiptap/pm/model';
import {parseTableFence} from './tableGrammar';

/** Atomic visual projection; edit the original typed block in normal Markdown mode. */
export const PreparedTableNode=Node.create<{readOnly:boolean}>({
  name:'preparedTable',group:'block',atom:true,selectable:true,
  addOptions(){return {readOnly:false};},
  addAttributes(){return {source:{default:'',rendered:false}};},
  parseHTML(){return [];},
  renderHTML({node}):DOMOutputSpec {
    const table=parseTableFence(String(node.attrs.source));
    const title=`${table.title} · d${table.die_sides}`;
    const rows:DOMOutputSpec=['table',{'aria-label':table.title},['tbody',{},...table.rows.map(row=>['tr',{'data-prepared-roll-row':row.row_id},
      ['th',{scope:'row'},row.min===row.max?String(row.min):`${row.min}–${row.max}`],['td',{},row.outcome]] as DOMOutputSpec)]];
    const attrs={'data-prepared-table':table.table_id};
    if(this.options.readOnly) return ['details',attrs,['summary',{},title],
      ['div',{'data-prepared-roll-source':String(node.attrs.source)}],rows];
    return ['section',attrs,['h4',{},title],rows,['small',{},'Prepared table · edit in Markdown']];
  },
});
