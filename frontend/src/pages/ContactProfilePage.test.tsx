import {act,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {MemoryRouter,Routes,Route,Link} from 'react-router-dom';
import {beforeEach,describe,expect,it,vi} from 'vitest';
import {ContactProfilePage} from './ContactProfilePage';
import {ManagedActorContacts} from '../components/ManagedActorContacts';
import * as api from '../api';
vi.mock('../api',async()=>{const original=await vi.importActual<typeof import('../api')>('../api');return {...original,getContactProfile:vi.fn(),getManagedProfile:async(_:number,_entity:string,key:number)=>({revision:"1",core:{full_name:key===1?"Person A":"Person B"},note:{state:"absent"},can_write_core:true,can_write_private:true}),
  getPlaceContext:async()=>({enabled:false}),getEditorialTagContext:async()=>({mode:"shared",shared_catalog:[]}),
  getProfileEditorialTags:async()=>({shared:[],internal:[],internal_catalog:[],revision:"a",can_write_shared:true,can_write_internal:true}),saveContactProfile:vi.fn(),getManagedProfiles:vi.fn(),getActorContacts:vi.fn()};});
vi.mock('../context/EditorContext',()=>({useEditor:()=>({canWrite:true,categories:[],subcategories:[]})}));
const profile=(name:string,id=1):api.ContactProfile=>({full_name:name,contacts:[],relations:[],revision:String(id).repeat(64),can_write:true,actors:[]});
const register=vi.fn();
function renderContact(){return render(<MemoryRouter initialEntries={['/people/1/contacts']}><Link to='/people/2/contacts'>Force other scope</Link><Routes><Route path='/people/:personId/contacts' element={<ContactProfilePage tenantId={1} register={register}/>}/></Routes></MemoryRouter>);}
beforeEach(()=>{vi.resetAllMocks();vi.spyOn(window,'confirm').mockReturnValue(true);});
describe('contact stale read journeys',()=>{
  it('locks editing during reload and ignores an old response after person changes',async()=>{
    let resolveOld!:(p:api.ContactProfile)=>void;const old=new Promise<api.ContactProfile>(resolve=>{resolveOld=resolve;});
    vi.mocked(api.getContactProfile).mockResolvedValueOnce(profile('Person A')).mockImplementationOnce(()=>old).mockResolvedValue(profile('Person B',2));
    vi.mocked(api.saveContactProfile).mockRejectedValue(new api.ApiError(409,'stale',{code:'STALE_REVISION'}));
    renderContact();const name=await screen.findByRole('textbox',{name:/Fullt navn/});
    fireEvent.change(name,{target:{value:'A draft'}});await waitFor(()=>expect(screen.getAllByRole('button',{name:'Lagre person'})[0]).toBeEnabled());fireEvent.click(screen.getAllByRole('button',{name:'Lagre person'})[0]);
    await screen.findByRole('alert');fireEvent.click(screen.getByRole('button',{name:'Last inn gjeldende status'}));
    await waitFor(()=>expect(name).toBeDisabled());
    fireEvent.click(screen.getByRole('link',{name:'Force other scope'}));
    await waitFor(()=>expect(screen.getByRole('textbox',{name:/Fullt navn/})).toHaveValue('Person B'));
    await act(async()=>resolveOld(profile('Old A response')));
    expect(screen.getByRole('textbox',{name:/Fullt navn/})).toHaveValue('Person B');
  });
  it('clears actor links and selection until the next actor response arrives',async()=>{
    let resolveNext!:(v:Awaited<ReturnType<typeof api.getActorContacts>>)=>void;
    vi.mocked(api.getManagedProfiles).mockResolvedValue([{id:1,full_name:'A person'}] as api.ManagedProfileRow[]);
    vi.mocked(api.getActorContacts).mockResolvedValueOnce([{person_id:1,person__full_name:'Actor A contact',title:null,role:null,status:'ACTIVE',publish_person:false}]).mockImplementationOnce(()=>new Promise(resolve=>{resolveNext=resolve;}));
    const view=render(<MemoryRouter><ManagedActorContacts tenantId={1} actorId={1}/></MemoryRouter>);
    await screen.findByRole('link',{name:'Actor A contact'});fireEvent.change(screen.getByRole('combobox',{name:'Knytt til eksisterende person'}),{target:{value:'A person'}});
    view.rerender(<MemoryRouter><ManagedActorContacts tenantId={1} actorId={2}/></MemoryRouter>);
    expect(screen.queryByRole('link',{name:'Actor A contact'})).not.toBeInTheDocument();
    expect(screen.getByRole('combobox',{name:'Knytt til eksisterende person'})).toHaveValue('');expect(screen.getByRole('combobox',{name:'Knytt til eksisterende person'})).toBeDisabled();
    expect(screen.queryByRole('link',{name:'Rediger kontakt hos aktøren'})).not.toBeInTheDocument();
    await act(async()=>resolveNext([{person_id:2,person__full_name:'Actor B contact',title:null,role:null,status:'ACTIVE',publish_person:false}]));
    expect(await screen.findByRole('link',{name:'Actor B contact'})).toHaveAttribute('href','/people/2/contacts?actor=2');
  });
});
