import type {SourceCitation} from './sourceReads'
export interface CitationGroup {key:string;document:string|null;references:SourceCitation[]}
export function citationGroups(items:SourceCitation[],derived:boolean,document:string,query:string) {
 const groups=new Map<string,CitationGroup>()
 const normalize=(value:string)=>value.replaceAll('_',' ').trim().replace(/\s+/g,' ').toLowerCase()
 const fieldQuery=normalize(query)
 for(const item of items){
  if((item.location_kind==='derived')!==derived||document&&item.document_id!==document)continue
  // Search the actual source field, not the enclosing check or reference path.
  const field=item.column_name??item.header_name??item.field_path.split('.').at(-1)??''
  if(fieldQuery&&!normalize(field).includes(fieldQuery))continue
  // Group references to a location for navigation; retain every field path, citation ID and quote action.
  const key=JSON.stringify([item.document_id,item.location_kind,item.record_number,item.column_name,item.page,item.header_name,item.char_start,item.char_end,item.location_kind==='derived'?item.field_path:null])
  const group=groups.get(key)??{key,document:item.document_id,references:[]};group.references.push(item);groups.set(key,group)
 }
 return [...groups.values()].sort((a,b)=>(a.document??'').localeCompare(b.document??'')||a.key.localeCompare(b.key,undefined,{numeric:true}))
}
export function sourceLocation(item:SourceCitation) {
 if(item.location_kind==='csv')return `CSV row ${item.record_number??'not available'} · Column: ${item.column_name??'not available'}`
 if(item.location_kind==='pdf')return `PDF page ${item.page??'not available'}`
 if(item.location_kind==='eml_header')return `Email header: ${item.header_name??'not available'}`
 if(item.location_kind==='eml_body')return `Email body · Characters ${item.char_start??'not available'}–${item.char_end??'not available'}`
 return 'Derived reference — not a direct document quote.'
}
