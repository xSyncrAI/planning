import {createContext,useContext} from 'react'
import type {ActivityPage,Execution,Progress,Ref,RunOutcomes} from './api'
export type ReadState={receivedAt?:string;error?:boolean;unsupported?:boolean}
export type Entry={ref:Ref;progress?:Progress;execution?:Execution;error?:boolean;outcomes?:RunOutcomes;activity?:ActivityPage;reads?:{execution?:ReadState;stages?:ReadState;outcomes?:ReadState;activity?:ReadState}}
export type Runtime={items:Entry[];selected:string|null;dialog:boolean;next:string|null;discoveryError:boolean;select:(r:Ref,open?:boolean)=>void;watch:(r:Ref)=>()=>void;close:()=>void;dismiss:()=>void;more:()=>void;first:()=>void;paged:boolean;entries:Record<string,Entry>;activityOpen:boolean;setActivityOpen:(open:boolean)=>void;activityCursor:string|null;activityMore:()=>void;activityFirst:()=>void;refresh:()=>void}
export const Context=createContext<Runtime|null>(null)
export const useProgress=()=>useContext(Context)
