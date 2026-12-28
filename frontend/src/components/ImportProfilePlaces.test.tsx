import {cleanup, render, screen, waitFor} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {
  createPlace, getPlaceContext, searchPlaces, type ImportPlaceRelation, type ImportReviewDetail,
  type ImportV2State, type PlaceRecord,
} from "../api";
import {ImportPlaceRule, ImportPlaceVisibility, ImportProfilePlaces} from "./ImportProfilePlaces";

vi.mock("../api", async source=>({...await source<typeof import("../api")>(),
  createPlace:vi.fn(), getPlaceContext:vi.fn(), searchPlaces:vi.fn(),
}));
const alta:PlaceRecord={id:2,name:"Alta",region:"Finnmark",municipality:"Alta",locality:"",
  country_code:"NO",kind:"MUNICIPALITY",revision:3,status:"ACTIVE"};
const tromso={...alta,id:3,name:"Tromsø",municipality:"Tromsø",region:"Troms"};
const row:ImportPlaceRelation={ordinal:13,revision:6,label:"Alta",options:[alta],status:"OPEN"};
const command={type:"PROFILE_PLACE",mode:"SELECT",place_ordinal:13,expected_place_revision:6,place_id:2,place_revision:3};
const props={tenantId:7,disabled:false,change:vi.fn(async()=>true),onEditing:vi.fn()};
function detail(related_places:ImportPlaceRelation[], type="actor"):ImportReviewDetail{
  return {candidate:{type,fields:{}},review:{decisions:{}},proposed_identity:"CREATE",
    related_places,place_available:true} as ImportReviewDetail;
}
beforeEach(()=>{
  vi.mocked(getPlaceContext).mockResolvedValue({enabled:true,can_create:false});
  vi.mocked(searchPlaces).mockResolvedValue({places:[tromso],history:[],sources:[],countries:{NO:"Norge"}});
});
afterEach(()=>{cleanup();vi.clearAllMocks();});

describe("Sted i profilgjennomgang",()=>{
  it("bekrefter bare én riktig stedsrad og viser bekreftelsen på profilen",async()=>{
    const user=userEvent.setup();
    const view=render(<ImportProfilePlaces {...props} detail={detail([row])}/>);
    expect(screen.getByText("Alta · Kommune · Finnmark · NO")).toBeVisible();
    await user.click(screen.getByRole("button",{name:"Bekreft Alta, Finnmark"}));
    expect(props.change).toHaveBeenCalledOnce();
    expect(props.change).toHaveBeenCalledWith(command);
    expect(searchPlaces).not.toHaveBeenCalled();
    view.rerender(<ImportProfilePlaces {...props} detail={detail([{...row,selected:alta,status:"APPROVED"}])}/>);
    expect(screen.getByRole("status")).toHaveTextContent("Bekreftet · Alta");
    expect(screen.getByRole("button",{name:"Endre sted"})).toBeVisible();
  });

  it("skiller et tettsted fra kommunen uten å velge eller publisere på forhånd",async()=>{
    const user=userEvent.setup();
    render(<ImportProfilePlaces {...props} detail={detail([{...row,options:[alta,{...alta,id:9,kind:"LOCALITY"}]}],"person")}/>);
    expect(screen.getByRole("button",{name:"Alta · Kommune · Finnmark · NO"})).toBeVisible();
    expect(props.change).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button",{name:"Alta · Tettsted/sted · Finnmark · NO"}));
    expect(props.change).toHaveBeenCalledOnce();
    expect(props.change).toHaveBeenCalledWith({...command,place_id:9});
  });

  it("legger til via direkte søk, endrer og fjerner privat utkast uten kilderad",async()=>{
    const user=userEvent.setup();
    const empty=detail([],"person");
    const view=render(<ImportProfilePlaces {...props} detail={empty}/>);
    await user.type(screen.getByLabelText("Legg til sted"),"Tromsø{Enter}");
    expect(searchPlaces).toHaveBeenCalledWith(7,"Tromsø","");
    await user.click(await screen.findByRole("button",{name:/Tromsø · Kommune/}));
    const manual={...command,place_ordinal:null,expected_place_revision:null,place_id:3};
    expect(props.change).toHaveBeenCalledOnce();
    expect(props.change).toHaveBeenCalledWith(manual);
    view.rerender(<ImportProfilePlaces {...props} detail={{...empty,additional_place:{origin:"USER",selected:tromso}}}/>);
    await user.click(screen.getByRole("button",{name:"Endre sted"}));
    expect(screen.getByLabelText("Legg til sted")).toBeVisible();
    await user.click(screen.getByRole("button",{name:"Avbryt"}));
    await user.click(screen.getByRole("button",{name:"Fjern sted"}));
    expect(props.change).toHaveBeenLastCalledWith({...manual,mode:"OMIT",place_id:null,place_revision:null});
  });

  it("viser offentlig bryter bare for aktør etter stedsbekreftelsen",async()=>{
    const user=userEvent.setup();
    const chosen:ImportPlaceRelation={...row,selected:alta,status:"APPROVED"};
    const view=render(<ImportPlaceVisibility {...props} detail={detail([row])}/>);
    expect(screen.queryByRole("switch")).toBeNull();
    view.rerender(<ImportPlaceVisibility {...props} detail={detail([chosen],"person")}/>);
    expect(screen.queryByRole("switch")).toBeNull();
    view.rerender(<ImportPlaceVisibility {...props} detail={detail([chosen])}/>);
    expect(screen.getByRole("switch",{name:/Vis sted offentlig/})).not.toBeChecked();
    expect(props.change).not.toHaveBeenCalled();
    await user.tab();
    await user.keyboard(" ");
    expect(props.change).toHaveBeenCalledOnce();
    expect(props.change).toHaveBeenCalledWith({...command,is_public:true});
    view.rerender(<ImportPlaceVisibility {...props} detail={detail([{...chosen,existing:true,is_public:true}])}/>);
    expect(screen.getByRole("switch")).toBeDisabled();
    expect(screen.getByRole("switch")).toBeChecked();
  });

  it("krever særskilt bekreftelse ved oppretting i fellesregisteret og nullstiller ved ny verdi",async()=>{
    vi.mocked(getPlaceContext).mockResolvedValue({enabled:true,can_create:true});
    vi.mocked(createPlace).mockResolvedValue({created:true,place:tromso});
    const user=userEvent.setup();
    render(<ImportProfilePlaces {...props} detail={detail([])}/>);
    await user.click(await screen.findByRole("button",{name:"Nytt felles sted"}));
    const submit=screen.getByRole("button",{name:"Opprett eller gjenbruk felles sted"});
    const confirm=screen.getByRole("checkbox",{name:/lagres i det felles registeret/});
    await user.type(screen.getByLabelText("Legg til sted"),"Tromsø");
    await user.type(screen.getByLabelText("Land"),"NO");
    expect(submit).toBeDisabled();
    await user.click(confirm);
    await user.type(screen.getByLabelText("Region"),"Troms");
    expect(submit).toBeDisabled();
    expect(createPlace).not.toHaveBeenCalled();
    await user.click(confirm);
    await user.click(submit);
    await waitFor(()=>expect(props.change).toHaveBeenCalledWith({...command,place_ordinal:null,expected_place_revision:null,place_id:3}));
    expect(createPlace).toHaveBeenCalledOnce();
  });

  it("viser antall og avvik før massevalg, velger kun manglende med eksplisitt bekreftelse",async()=>{
    const user=userEvent.setup();
    const state={id:17,payload:{selection:{selection_key:"scope"},rules:[]},
      summary:{missing_place_scope:{total:11,missing:8,sourced:1,excluded:1,already_set:1}}} as unknown as ImportV2State;
    render(<ImportPlaceRule tenantId={7} disabled={false} state={state} onChange={props.change}/>);
    expect(screen.getByText(/8 av 11.*1 har sted i kilden.*1 har et annet massevalg.*1 er utelatt/)).toBeVisible();
    await user.type(screen.getByLabelText("Legg til sted"),"Tromsø{Enter}");
    await user.click(await screen.findByRole("button",{name:/Tromsø · Kommune/}));
    expect(props.change).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button",{name:"Bekreft Tromsø for 8 profiler"}));
    expect(props.change).toHaveBeenCalledOnce();
    expect(props.change).toHaveBeenCalledWith({place_id:3,place_revision:3});
  });
});
