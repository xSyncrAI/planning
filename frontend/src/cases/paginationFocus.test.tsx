import {useState} from 'react'
import {act,fireEvent,render,screen} from '@testing-library/react'
import {describe,it,expect} from 'vitest'
import {usePaginationFocus} from './paginationFocus'
function Harness(){const f=usePaginationFocus(),[old,setOld]=useState(true);return <><h2 tabIndex={-1} ref={f.target}>Loaded records</h2><button onClick={e=>f.start(e.currentTarget)}>More</button>{old&&<button>Old reference</button>}<button>Surviving control</button><button onClick={()=>{setOld(false);f.complete()}}>Complete</button><button onClick={()=>f.cancel()}>Cancel</button></>}
describe('pagination focus recovery',()=>{
 it('recovers when focus moves into a replaced reference',()=>{render(<Harness/>);const more=screen.getByText('More');more.focus();fireEvent.click(more);screen.getByText('Old reference').focus();fireEvent.click(screen.getByText('Complete'));expect(screen.getByText('Loaded records')).toHaveFocus()})
 it('preserves deliberately moved surviving focus',()=>{render(<Harness/>);const more=screen.getByText('More');more.focus();fireEvent.click(more);const surviving=screen.getByText('Surviving control');surviving.focus();fireEvent.click(screen.getByText('Complete'));expect(surviving).toHaveFocus()})
 it('does not steal focus following cancellation',()=>{render(<Harness/>);const more=screen.getByText('More');more.focus();fireEvent.click(more);fireEvent.click(screen.getByText('Cancel'));act(()=>screen.getByText('Old reference').focus());fireEvent.click(screen.getByText('Complete'));expect(screen.getByText('Loaded records')).not.toHaveFocus()})
})
