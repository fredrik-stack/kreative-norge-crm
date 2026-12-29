import {cleanup,render,screen} from "@testing-library/react";
import {MemoryRouter} from "react-router-dom";
import {afterEach,expect,it,vi} from "vitest";
import {readImportV2,type ImportV2State} from "../api";
import {ImportV2Page} from "./ImportV2Page";

vi.mock("../context/EditorContext",()=>({useEditor:()=>({tenants:[{id:2,name:"Testkontor"}]})}));
vi.mock("../api",async original=>({...await original<typeof import("../api")>(),
 readImportV2:vi.fn(),getImportV2Context:async()=>({enabled:true,review_available:true}),
 listImportV2Jobs:async()=>({jobs:[]}),importV2Source:async()=>({sheets:{}}),
}));
vi.mock("../components/ImportReviewWorkspace",()=>({
 ImportReviewWorkspace:()=><div>Gyldig gjennomgang</div>, resumeReviewPosition:()=>({}),
}));

afterEach(cleanup);
it.each([
 ["COMPLETED",true,3,false],["CANCELLED",true,3,false],["DRAFT",false,3,false],
 ["DRAFT",true,4,false],["DRAFT",true,3,true],
] as const)("Smal visning av %s, mapping %s, reviewer %s",async(status,mapping_complete,reviewer_id,allowed)=>{
 vi.mocked(readImportV2).mockResolvedValue({
  id:17,status,revision:1,summary:{counts:{}},payload:{settings:{reviewer_id},branch:"PACKAGE",
   mapping_complete,mapping:{},selection:{scope:"ALL"},candidates:[],rules:[]},
 } as unknown as ImportV2State);
 render(<MemoryRouter initialEntries={["/import?step=review&job=17"]}>
   <ImportV2Page reviewOnly tenantId={2} userId={3} register={vi.fn()}/>
 </MemoryRouter>);
 expect(await screen.findByText(allowed?"Gyldig gjennomgang":"Åpne denne siden på en datamaskin for å fortsette.")).toBeVisible();
 expect(screen.queryByText("Mapping")).toBeNull();
 expect(screen.queryByText("Analyse")).toBeNull();
});
