import {act, cleanup, render, screen, waitFor} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {
  createPlace, getPlaceContext, readBackPlace, searchPlaces, lookupImportPlace, type ImportPlaceRelation, type ImportReviewDetail,
  type ImportV2State, type PlaceRecord,
} from "../api";
import {ImportPlaceRule, ImportPlaceVisibility, ImportProfilePlaces} from "./ImportProfilePlaces";

vi.mock("../api", async source=>({...await source<typeof import("../api")>(),
  createPlace:vi.fn(), getPlaceContext:vi.fn(), readBackPlace:vi.fn(), searchPlaces:vi.fn(), lookupImportPlace:vi.fn(),
}));
const alta:PlaceRecord={id:2,name:"Alta",region:"Finnmark",municipality:"Alta",locality:"",
  country_code:"NO",kind:"MUNICIPALITY",revision:3,status:"ACTIVE"};
const tromso={...alta,id:3,name:"Tromsø",municipality:"Tromsø",region:"Troms"};
const row:ImportPlaceRelation={ordinal:13,revision:6,label:"Alta",options:[alta],status:"OPEN"};
const command={type:"PROFILE_PLACE",mode:"SELECT",place_ordinal:13,expected_place_revision:6,place_id:2,place_revision:3};
const props={tenantId:7,disabled:false,change:vi.fn(async()=>true),onEditing:vi.fn()};
function detail(related_places:ImportPlaceRelation[], type="actor"):ImportReviewDetail{
  return {candidate:{type,fields:{}},review:{decisions:{}},proposed_identity:"CREATE",job_id:17,analysis_revision:2,model_trial:false,
    related_places,place_available:true} as ImportReviewDetail;
}
beforeEach(()=>{
  vi.mocked(getPlaceContext).mockResolvedValue({enabled:true,can_create:false});
  vi.mocked(searchPlaces).mockResolvedValue({places:[tromso],history:[],sources:[],countries:{NO:"Norge"}});
});
afterEach(()=>{cleanup();vi.clearAllMocks();});

describe("Sted i profilgjennomgang",()=>{
  const catalog={name:"Larvik",country_code:"NO",region:"Vestfold",municipality:"Larvik",kind:"MUNICIPALITY",
    key:"SSB_KLASS_131|3909|3262",namespace:"SSB_KLASS_131",external_id:"3909",version:"3262",source_digest:"digest",
    attribution:"SSB Klass",source_url:"https://data.ssb.no/api/klass/v1/versions/3262"};

  it("godkjenner et kontrollert stedsforslag uten stedsrad med ett klikk og beholder kilden",async()=>{
    const user=userEvent.setup();
    const place={name:catalog.name,kind:"MUNICIPALITY" as const,country_code:"NO" as const,
      source_url:"https://example.org/kommune",option:catalog};
    const card={contacts:[],stamp:"card",image_revision:0,research:{
      stamp:"source",fields:{},model_id:"fixture",expires_at:"2099-01-01",abstentions:{},place,
    }};
    const trial={...detail([]),model_trial:true};
    const view=render(<ImportProfilePlaces {...props} detail={trial}/>);
    await user.type(screen.getByLabelText("Legg til sted"),"Kladdeby");
    view.rerender(<ImportProfilePlaces {...props} detail={{...trial,card}}/>);
    expect(screen.getByLabelText("Legg til sted")).toHaveValue("Kladdeby");
    expect(screen.getByRole("link",{name:"Kilde for sted"})).toHaveAttribute("href",place.source_url);
    await user.click(screen.getByRole("button",{name:"Godkjenn Larvik"}));
    expect(props.change).toHaveBeenCalledOnce();
    expect(props.change).toHaveBeenCalledWith({type:"PROFILE_PLACE",mode:"RESEARCH",place_ordinal:null,
      expected_place_revision:null,research_stamp:"source",option_key:catalog.key,option_version:catalog.source_digest});
    view.rerender(<ImportProfilePlaces {...props} detail={{...trial,additional_place:{catalog,evidence_url:place.source_url}}}/>);
    expect(screen.getByRole("status")).toHaveTextContent("Bekreftet");
    expect(screen.getByRole("link",{name:"Kilde for sted"})).toHaveAttribute("href",place.source_url);
    expect(screen.queryByRole("button",{name:"Godkjenn Larvik"})).toBeNull();
  });

  it("beholder uavklart tekst ved retur uten ny oppretting eller eksternt søk",async()=>{
    const user=userEvent.setup();
    const trial={...detail([]),model_trial:true};
    const view=render(<ImportProfilePlaces {...props} detail={trial}/>);
    await user.type(screen.getByLabelText("Legg til sted"),"Prøveøya");
    await user.click(screen.getByRole("button",{name:"Behold som uavklart"}));
    expect(props.change).toHaveBeenCalledWith({type:"PROFILE_PLACE",mode:"DEFER",place_ordinal:null,
      expected_place_revision:null,text:"Prøveøya"});
    view.rerender(<ImportProfilePlaces {...props} detail={{...trial,
      additional_place:{unresolved:"Prøveøya",problem:"PLACE_REQUIRES_CHOICE"}}}/>);
    expect(screen.getByRole("status")).toHaveTextContent("Uavklart · Prøveøya");
    await user.click(screen.getByRole("button",{name:"Endre"}));
    expect(screen.getByLabelText("Legg til sted")).toHaveValue("Prøveøya");
    expect(createPlace).not.toHaveBeenCalled();
    expect(lookupImportPlace).not.toHaveBeenCalled();
  });

  it("sender kun offentlig stedsnavn ved eget valg, avklarer skrivemåte og bydel og avviser personoppslag",async()=>{
    const user=userEvent.setup();
    const trial={...detail([]),model_trial:true,card:{stamp:"c",contacts:[],image_revision:0,discovery:true}};
    trial.review.ordinal=4;
    trial.review.revision=3;
    const view=render(<ImportProfilePlaces {...props} detail={trial}/>);
    vi.mocked(lookupImportPlace).mockResolvedValue({sources:[{...catalog,confirmation_token:"signed",
      name:"Prøvevika",municipality:"Testby",region:"Testfylke",place_type:"Bydel",kind:"LOCALITY"}]});
    await user.type(screen.getByLabelText("Legg til sted"),"Prøvevik{Enter}");
    expect(lookupImportPlace).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button",{name:/Søk offentlig stedsnavn/}));
    expect(lookupImportPlace).toHaveBeenCalledWith(7,17,2,4,3,"Prøvevik");
    expect(props.change).not.toHaveBeenCalled();
    await user.click(await screen.findByRole("button",{name:/Prøvevika · Bydel · Testby/}));
    expect(props.change).toHaveBeenCalledWith({type:"PROFILE_PLACE",mode:"SSR",confirmation_token:"signed",
      place_ordinal:null,expected_place_revision:null});
    view.rerender(<ImportProfilePlaces {...props} detail={{...trial,candidate:{...trial.candidate,type:"person"}}}/>);
    expect(screen.queryByRole("button",{name:/Søk offentlig stedsnavn/})).toBeNull();
    expect(createPlace).not.toHaveBeenCalled();
  });

  it("viser kildestedets faktiske type og lagrer bare katalogreferansen i sperret prøve",async()=>{
    const user=userEvent.setup();
    const place={...row,label:"Larvik",options:[],catalog_options:[catalog],revision:0};
    const trial={...detail([place]),model_trial:true};
    const view=render(<ImportProfilePlaces {...props} detail={trial}/>);
    expect(screen.getByRole("link",{name:"SSB Klass"})).toHaveAttribute("href",catalog.source_url);
    expect(screen.queryByText(/Inngår i samlet/)).toBeNull();
    await user.click(screen.getByRole("button",{name:"Godkjenn Larvik kommune"}));
    expect(props.change).toHaveBeenCalledWith({type:"PROFILE_PLACE",mode:"CATALOG",source_key:catalog.key,
      source_digest:catalog.source_digest,place_ordinal:13,expected_place_revision:0});
    view.rerender(<ImportProfilePlaces {...props} detail={{...trial,related_places:[{...place,catalog,status:"APPROVED"}]}}/>);
    expect(screen.getByRole("status")).toHaveTextContent("Bekreftet · Larvik kommune · Vestfold · Norge · Kun i utkast");
    expect(screen.queryByRole("button",{name:/Godkjenn/})).toBeNull();
    expect(searchPlaces).not.toHaveBeenCalled();
    expect(createPlace).not.toHaveBeenCalled();
  });

  it("viser tydelig hva gruppegodkjenningen omfatter og søker i annet land ved endring",async()=>{
    vi.mocked(searchPlaces).mockResolvedValue({places:[],history:[],sources:[],countries:{NO:"Norge",SE:"Sverige"}});
    const user=userEvent.setup();
    const place={...row,label:"Larvik",query:"Larvik",options:[],catalog_options:[catalog],catalog_offer:catalog,
      fields:{country_code:"NO",kind:"MUNICIPALITY"},revision:0};
    render(<ImportProfilePlaces {...props} detail={{...detail([place]),model_trial:true}}/>);
    expect(screen.getByText(/Inngår i samlet/)).toBeVisible();
    expect(screen.getByRole("button",{name:"Godkjenn Larvik"})).toBeVisible();
    await user.click(screen.getByRole("button",{name:"Endre"}));
    expect(await screen.findByRole("option",{name:"Sverige"})).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Land for søk"),"SE");
    await waitFor(()=>expect(searchPlaces).toHaveBeenLastCalledWith(7,"Larvik","SE"));
    expect(props.change).not.toHaveBeenCalled();
    expect(createPlace).not.toHaveBeenCalled();
  });

  it("bekrefter bare én riktig stedsrad og viser bekreftelsen på profilen",async()=>{
    const user=userEvent.setup();
    const view=render(<ImportProfilePlaces {...props} detail={detail([row])}/>);
    expect(screen.getByText("Alta · Kommune · Finnmark · Norge")).toBeVisible();
    expect(screen.queryByText("Alta")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button",{name:"Godkjenn Alta kommune"}));
    expect(props.change).toHaveBeenCalledOnce();
    expect(props.change).toHaveBeenCalledWith(command);
    expect(searchPlaces).not.toHaveBeenCalled();
    view.rerender(<ImportProfilePlaces {...props} detail={detail([{...row,selected:alta,status:"APPROVED"}])}/>);
    expect(screen.getByRole("status")).toHaveTextContent("Bekreftet · Alta");
    expect(screen.getByRole("button",{name:"Endre"})).toBeVisible();
  });

  it("skiller et tettsted fra kommunen uten å velge eller publisere på forhånd",async()=>{
    const user=userEvent.setup();
    render(<ImportProfilePlaces {...props} detail={detail([{...row,options:[alta,{...alta,id:9,kind:"LOCALITY"}]}],"person")}/>);
    expect(screen.getByRole("button",{name:"Alta · Kommune · Finnmark · Norge"})).toBeVisible();
    expect(props.change).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button",{name:"Alta · Tettsted/sted · Finnmark · Norge"}));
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
    await user.click(screen.getByRole("button",{name:"Endre"}));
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
    vi.mocked(searchPlaces).mockResolvedValue({places:[],history:[],sources:[],countries:{NO:"Norge"}});
    vi.mocked(createPlace).mockResolvedValue({created:true,place:tromso});
    const user=userEvent.setup();
    render(<ImportProfilePlaces {...props} detail={detail([])}/>);
    expect(screen.queryByRole("button",{name:"Opprett nytt sted"})).toBeNull();
    await user.type(screen.getByLabelText("Legg til sted"),"Tromsø{Enter}");
    await user.click(await screen.findByRole("button",{name:"Opprett nytt sted"}));
    const submit=screen.getByRole("button",{name:"Opprett eller gjenbruk felles sted"});
    const confirm=screen.getByRole("checkbox",{name:/lagres i det felles registeret/});
    await user.selectOptions(screen.getByLabelText("Land"),"NO");
    expect(submit).toBeDisabled();
    await user.click(confirm);
    await user.type(screen.getByLabelText("Region"),"Troms");
    expect(submit).toBeDisabled();
    expect(createPlace).not.toHaveBeenCalled();
    await user.click(confirm);
    await user.click(submit);
    await waitFor(()=>expect(props.change).toHaveBeenCalledWith({...command,place_ordinal:null,expected_place_revision:null,place_id:3}));
    expect(createPlace).toHaveBeenCalledOnce();
    expect(createPlace).toHaveBeenCalledWith(7,expect.objectContaining({import_review:{job_id:17,revision:2}}));
  });

  it("utelater ukjent kildested direkte uten å opprette noe i en sperret prøve",async()=>{
    vi.mocked(getPlaceContext).mockResolvedValue({enabled:true,can_create:true});
    vi.mocked(searchPlaces).mockResolvedValue({places:[],history:[],sources:[],countries:{NO:"Norge"}});
    const user=userEvent.setup();
    const trial={...detail([{...row,query:"Alta",options:[],fields:{country_code:"NO"}}]),model_trial:true};
    render(<ImportProfilePlaces {...props} detail={trial}/>);
    expect(screen.getByText(/Ingen sikker stedskobling/)).toBeVisible();
    expect(screen.queryByRole("button",{name:"Søk etter steder"})).toBeNull();
    await user.click(screen.getByRole("button",{name:"Endre sted"}));
    expect(screen.getByLabelText("Søk etter sted")).toHaveValue("Alta");
    expect(screen.getByLabelText("Land for søk")).toHaveValue("NO");
    await screen.findByText(/Ingen aktive treff/);
    expect(screen.queryByRole("button",{name:"Opprett nytt sted"})).toBeNull();
    await user.click(screen.getByRole("button",{name:"Fortsett uten sted"}));
    expect(props.change).toHaveBeenCalledWith({...command,mode:"OMIT",place_id:null,place_revision:null});
    expect(createPlace).not.toHaveBeenCalled();
  });

  it("leser kvittering for samme sted ved nettbrudd og oppretter ikke på nytt",async()=>{
    const user=userEvent.setup();
    vi.mocked(getPlaceContext).mockResolvedValue({enabled:true,can_create:true});
    vi.mocked(searchPlaces).mockResolvedValue({places:[],history:[],countries:{NO:"Norge"},sources:[
      {name:alta.name,key:"SSB|2|1",region:alta.region,country_code:"NO",kind:alta.kind,municipality:alta.name,
       attribution:"Prøvekilde",source_url:"https://example.invalid",current:true,namespace:"SSB",external_id:"2",version:"1"},
    ]});
    vi.mocked(createPlace).mockRejectedValueOnce(new Error("offline"));
    vi.mocked(readBackPlace).mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce({committed:true,current:true,place:alta});
    render(<ImportProfilePlaces {...props} detail={detail([])}/>);
    await user.type(screen.getByLabelText("Legg til sted"),"Alta{Enter}");
    await user.click(await screen.findByRole("button",{name:"Opprett nytt sted"}));
    const submit=screen.getByRole("button",{name:/Bruk Alta/});
    expect(submit).toBeDisabled();
    await user.click(screen.getByRole("checkbox",{name:/lagres i det felles registeret/}));
    await user.click(submit);
    expect(props.change).not.toHaveBeenCalled();
    await user.click(await screen.findByRole("button",{name:"Kontroller stedsopprettelse"}));
    expect(createPlace).toHaveBeenCalledOnce();
    const op=vi.mocked(createPlace).mock.calls[0][1] as {operation_id:string};
    expect(op).toMatchObject({source_key:"SSB|2|1",import_review:{job_id:17,revision:2}});
    expect(vi.mocked(readBackPlace).mock.calls).toEqual([[7,op.operation_id],[7,op.operation_id]]);
    expect(props.change).toHaveBeenCalledOnce();
    expect(props.change).toHaveBeenCalledWith({...command,place_ordinal:null,expected_place_revision:null});
  });

  it("søker mens man skriver og ignorerer sene treff fra en tidligere spørring",async()=>{
    const user=userEvent.setup();
    type Results=Awaited<ReturnType<typeof searchPlaces>>;
    let finish!:(results:Results)=>void;
    vi.mocked(searchPlaces).mockReturnValueOnce(new Promise(resolve=>{finish=resolve;}));
    render(<ImportProfilePlaces {...props} detail={detail([])}/>);
    const input=screen.getByLabelText("Legg til sted");
    await user.type(input,"Alta");
    await waitFor(()=>expect(searchPlaces).toHaveBeenCalledWith(7,"Alta",""));
    expect(input).toBeEnabled();
    await user.clear(input);
    await user.type(input,"Tromsø");
    const hit=await screen.findByRole("button",{name:/Tromsø · Kommune/});
    await act(async()=>finish({places:[alta],history:[],sources:[],countries:{NO:"Norge"}}));
    expect(screen.queryByRole("button",{name:/Alta · Kommune/})).toBeNull();
    expect(screen.queryByRole("button",{name:"Opprett nytt sted"})).toBeNull();
    expect(props.change).not.toHaveBeenCalled();
    await user.click(hit);
    expect(props.change).toHaveBeenCalledOnce();
  });

  it("holder stedet valgfritt uten å avlede stedsforslag fra et misvisende navn",async()=>{
    const profile=detail([]);
    profile.candidate.fields.name="Alta interiør i Tromsø";
    render(<ImportProfilePlaces {...props} detail={profile}/>);
    expect(screen.getByLabelText("Legg til sted")).toHaveValue("");
    await waitFor(()=>expect(props.onEditing).toHaveBeenCalledWith("place",false,false));
    expect(searchPlaces).not.toHaveBeenCalled();
    expect(props.change).not.toHaveBeenCalled();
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
