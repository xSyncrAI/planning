import ShieldOutlined from '@mui/icons-material/ShieldOutlined'
import DescriptionOutlined from '@mui/icons-material/DescriptionOutlined'
import BalanceOutlined from '@mui/icons-material/BalanceOutlined'
import FactCheckOutlined from '@mui/icons-material/FactCheckOutlined'
import Check from '@mui/icons-material/Check'
import type {StageId} from './api'
function Document({scan=false}:{scan?:boolean}){return <div className="scene-document"><div className="scene-doc-title">INVOICE</div>{[0,1,2,3,4].map(i=><i key={i} className={`scene-line ${i===0?'tint':i%2?'':'short'}`}/>)}{scan&&<div className="scene-scanner"/>}</div>}
export function StageIllustration({stage,running,done}:{stage:StageId;running:boolean;done:boolean}){
 return <div className={`pipeline-scene ${running?'scene-running':''}`} data-stage={stage} data-running={running} aria-hidden="true">
  {stage==='readiness'&&<><Document/><div className="scene-shield"><ShieldOutlined/></div></>}
  {stage==='extraction'&&<><Document scan/><div className="scene-fields">{['Invoice number','Supplier','Invoice total'].map(name=><div className="scene-field" key={name}><b>{name}</b><i/></div>)}</div></>}
  {stage==='matching'&&<><Document/><div className="scene-links">{['Supplier','Purchase order','Receipt'].map(name=><div className="scene-field" key={name}><DescriptionOutlined/><b>{name}</b></div>)}</div></>}
  {stage==='reconciliation'&&<><div className="scene-compare">{['Invoice','Supporting records'].map(name=><div className="scene-compare-column" key={name}><strong>{name}</strong>{['Price','Quantity','Total'].map(label=><div className="scene-compare-row" key={label}><span>{label}</span><span/></div>)}</div>)}</div><div className="scene-balance"><BalanceOutlined/></div></>}
  {stage==='outcomes'&&<><div className="scene-tray">{[0,1,2].map(i=><div key={i} className="scene-report"><FactCheckOutlined/><i className="scene-line"/><i className="scene-line short"/></div>)}</div>{done&&<div className="scene-result-seal"><Check/></div>}</>}
 </div>
}
