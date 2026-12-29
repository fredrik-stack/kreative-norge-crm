import {fireEvent, render, screen} from "@testing-library/react";
import {expect, it, vi} from "vitest";
import type {ImportV2Context, ImportV2Source, ImportMappingPreview} from "../api";
import {ImportMappingStep} from "./ImportMappingStep";
import {buildMapping, mappedSheets, type RowMeanings} from "./importMapping";

const source:ImportV2Source={
  sheets:{Liste:{headers:["Aktør","Kontaktperson"],suggested_profile:"mixed",rows_count:2}},
  suggestions:{Liste:[
    {column:"Aktør",target:["AKTØRER","name"],status:"SUGGESTED",samples:["Scenen","Scenen"]},
    {column:"Kontaktperson",target:["PERSONER","full_name"],status:"SUGGESTED",samples:["Ola","Kari"]},
  ]},
};

it("requires a per-sheet decision and preserves separate, linked and corrected meanings",()=>{
  const state=mappedSheets(source,{});
  const build=(meanings:RowMeanings)=>buildMapping(source,["Liste"],state.choices,{}, {},state.profiles,{},meanings);
  expect(build(state.meanings).complete).toBe(false);
  const change=vi.fn();
  const renderStep=(meanings:RowMeanings, preview?:ImportMappingPreview)=>{
    const checked=build(meanings);
    return <ImportMappingStep source={source} context={{} as ImportV2Context} mapping={state.choices} selectedSheets={["Liste"]}
      disabled={false} complete={checked.complete&&!!preview&&!preview.groups_pending} checking={false} status=""
      issues={checked.issues} total={checked.total} phones={{}} places={{}} tenant={1} job={1}
      profiles={state.profiles} meanings={meanings} onMeaning={change} onProfile={vi.fn()} preview={preview}
      retry={vi.fn()} loadedRows={{}} setLoaded={vi.fn()} onPhone={vi.fn()} onPlace={vi.fn()} onSheets={vi.fn()}
      onChoice={vi.fn()} onSave={vi.fn()}/>;
  };
  const view=render(renderStep({}));
  expect(screen.getByText(/Ola blir kontaktperson hos Scenen/)).toBeVisible();
  const meaning=()=>screen.getByLabelText(/Hva betyr hver rad/);
  expect(meaning()).toHaveValue("");
  fireEvent.change(meaning(),{target:{value:"independent"}});
  expect(change).toHaveBeenCalledWith("Liste",{link_rows:false});
  const independent={Liste:{link_rows:false}};
  const preview={basis:"x",correction:false,unchanged:false,counts:{actor:2,person:2,link:0,place:0},before:{},
    contacts:0,retained_rules:0,removed_rules:[],removed_exclusions:0,new_selection:false,reviewed:0,images:0,
    main_cards:4,analyzed:false};
  view.rerender(renderStep(independent,preview));
  expect(screen.getByRole("alert")).toHaveTextContent("Ingen koblinger");
  expect(screen.getByText(/4 hovedkort/)).toBeVisible();
  expect(mappedSheets(source,build(independent).result).meanings).toEqual(independent);
  fireEvent.change(meaning(),{target:{value:"linked"}});
  expect(change).toHaveBeenCalledWith("Liste",{link_rows:true});
  const linked={Liste:{link_rows:true}};
  view.rerender(renderStep(linked,{...preview,correction:true,groups_pending:true,counts:{...preview.counts,link:2},
    row_groups:[{kind:"actor",key:"actor:2",name:"Scenen",rows:[2,3],sheet:"Liste"}]}));
  expect(screen.getByText("Bekreft ny revisjon og fortsett")).toBeDisabled();
  fireEvent.change(screen.getByLabelText(/Scenen · Liste · rad 2, 3/),{target:{value:"same"}});
  const grouped={link_rows:true,row_groups:{"actor:2":true}};
  expect(change).toHaveBeenCalledWith("Liste",grouped);
  expect(mappedSheets(source,build({Liste:grouped}).result).meanings.Liste).toEqual(grouped);
});
