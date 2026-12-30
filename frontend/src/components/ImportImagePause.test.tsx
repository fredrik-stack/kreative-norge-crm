import {act,cleanup,fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {ImportPrivateImagePanel} from "./ImportPrivateImagePanel";
import * as api from "../api";

vi.mock("../api",async original=>({
  ...await original<typeof api>(),getImportImageState:vi.fn(),renewImportImages:vi.fn(),approveImportImage:vi.fn(),
}));

afterEach(()=>{
  cleanup();
  vi.useRealTimers();
  vi.clearAllMocks();
});

it.each([2,15,30,60])("preserves saved images across a %i minute background pause without a fresh search",async minutes=>{
  vi.useFakeTimers();
  const start=Date.now();
  const minute=60_000;
  const expired=minutes>=30;
  vi.mocked(api.getImportImageState).mockImplementation(async(_tenant,_job,ordinal)=>{
    const remaining=30*minute-(Date.now()-start);
    return {
      image:{id:1,revision:1,status:"APPROVED",preparation:{id:9,ordinal,kind:"UPLOAD",
        rendition_set_id:3,status:"PREPARED",operation_id:"saved"}},
      revision:1,prepared:null,rights_text:"Prøve",network_available:true,keep_status:null,
      stale_image:false,image_error:null,expires_in_ms:remaining>0?remaining:null,
      candidates:remaining>0?[{ref:"preview",provider:"BRAVE",domain:"test.invalid",suggested_kind:"photo"}]:[],
      suggestions:{provider:"BRAVE",website:false,status:remaining>0?"FOUND":"EXPIRED",can_renew:true,
        can_search:true,remaining:1,exhausted:false,can_fallback:false},
    };
  });
  const editing=vi.fn();
  const panel=(ordinal:number)=><ImportPrivateImagePanel tenantId={1} jobId={2} revision={3}
    ordinal={ordinal} organizationId={null} onEditing={editing}/>;
  const view=render(panel(0));
  await act(async()=>{await vi.advanceTimersByTimeAsync(0);});
  fireEvent.click(screen.getByRole("button",{name:"Vis flere bilder"}));
  fireEvent.click(screen.getByRole("button",{name:/Velg treff/}));
  expect(screen.getByLabelText("Valgt bilde")).toBeVisible();
  // A suspended tab may resume before timers fire. Simulate that ordering.
  vi.setSystemTime(start+minutes*minute);
  fireEvent(document,new Event("visibilitychange"));
  await act(async()=>{await vi.advanceTimersByTimeAsync(1);});
  expect(Boolean(screen.queryByLabelText("Valgt bilde"))).toBe(!expired);
  expect(editing).toHaveBeenLastCalledWith(!expired,false);
  expect(screen.getByRole("img",{name:/Privat forhåndsvisning/})).toBeVisible();
  if(!expired)fireEvent.click(screen.getByRole("button",{name:/Velg treff/}));
  await act(async()=>view.rerender(panel(1)));
  await act(async()=>view.rerender(panel(0)));
  expect(screen.getByRole("img",{name:/Privat forhåndsvisning/})).toBeVisible();
  expect(screen.getByLabelText("Bildefil")).toBeEnabled();
  expect(Boolean(screen.queryByRole("button",{name:"Vis flere bilder"}))).toBe(!expired);
  expect(api.renewImportImages).not.toHaveBeenCalled();
  expect(api.approveImportImage).not.toHaveBeenCalled();
});
