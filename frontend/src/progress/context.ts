import {createContext,useContext} from 'react'
import type {Execution,Progress,Ref} from './api'
export type Entry={ref:Ref;progress?:Progress;execution?:Execution;error?:boolean}
export type Runtime={items:Entry[];selected:string|null;dialog:boolean;next:string|null;discoveryError:boolean;select:(r:Ref,open?:boolean)=>void;watch:(r:Ref)=>()=>void;close:()=>void;dismiss:()=>void;more:()=>void;first:()=>void;paged:boolean;entries:Record<string,Entry>}
export const Context=createContext<Runtime|null>(null)
export const useProgress=()=>useContext(Context)

