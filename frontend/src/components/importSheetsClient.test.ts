import {afterEach,beforeEach,expect,it,vi} from "vitest";
import {readSnapshot,readWorkbook,requestSheetsAccess,spreadsheetId,type Workbook} from "./importSheetsClient";

const token={value:"temporary",expires:Number.MAX_SAFE_INTEGER};
const signal=new AbortController().signal;
const book:Workbook={id:"synthetic",title:"Eksempel",tabs:[{title:"O'Brien",hidden:false},{title:"Privat",hidden:true}]};
const fetchMock=vi.fn();
beforeEach(()=>{vi.stubGlobal("fetch",fetchMock);});
afterEach(()=>{vi.unstubAllGlobals();vi.resetAllMocks();});
const respond=(value:unknown,status=200)=>fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(value),{status}));

it("accepts a Sheets URL for the signed-in account and rejects a different destination before fetching",async()=>{
  expect(spreadsheetId("https://docs.google.com/spreadsheets/u/2/d/abc-123_xyz/edit#gid=3")).toBe("abc-123_xyz");
  for(const link of ["https://example.invalid/spreadsheets/d/test","http://docs.google.com/spreadsheets/d/test",
    "https://docs.google.com/spreadsheets/d/e/published/pubhtml","invalid"]){
    await expect(readWorkbook(link,token,signal)).rejects.toThrow("Google Sheets-lenke");
  }
  expect(fetchMock).not.toHaveBeenCalled();
});

it("fetches only titles and identifies hidden tabs without loading values",async()=>{
  respond({properties:{title:"Eksempel"},sheets:[
    {properties:{title:"O'Brien",sheetType:"GRID"}},{properties:{title:"Privat",sheetType:"GRID",hidden:true}},
    {properties:{title:"Graf",sheetType:"OBJECT"}},
  ]});
  expect(await readWorkbook("https://docs.google.com/spreadsheets/d/synthetic",token,signal)).toEqual(book);
  expect(fetchMock).toHaveBeenCalledTimes(1);
  const [url,options]=fetchMock.mock.calls[0];
  expect(new URL(url).searchParams.get("fields")).toEqual("properties(title),sheets(properties(title,hidden,sheetType))");
  expect(options).toMatchObject({credentials:"omit",cache:"no-store",redirect:"error",referrerPolicy:"no-referrer"});
});

it("quotes an apostrophe in A1 notation, keeps blank source rows and sends formatted values only",async()=>{
  respond({valueRanges:[{values:[["Navn","Kode"],["Scene","001"],[],["Lyd",false]]}]});
  const result=await readSnapshot(book,["O'Brien"],{},token,signal);
  expect(result.total).toEqual(2);
  expect(result.branch).toBe("CUSTOM");
  expect(new URL(fetchMock.mock.calls[0][0]).searchParams.getAll("ranges")).toEqual(["'O''Brien'"]);
  const reader=new FileReader();
  const data=new Promise(resolve=>{reader.onload=()=>resolve(JSON.parse(String(reader.result)));});
  reader.readAsText(result.file);
  expect(await data).toEqual({version:1,sheets:[{title:"O'Brien",values:[["Navn","Kode"],["Scene","001"],[],["Lyd","false"]]}]});
});

it("rejects missing headings, an empty copy and rows outside source limits",async()=>{
  for(const [values,message] of [
    [[["A","A"]],"unik overskrift"],
    [[["A"],[""]],"ingen datarader"],
    [[["A"],["v","ekstra"]],"uten kolonneoverskrift"],
    [[["A"],["t".repeat(8001)]],"8 000 tegn"],
    [[["A"],...Array(5001).fill(["test"])],"5 000 datarader"],
  ] as const){
    respond({valueRanges:[{values}]});
    await expect(readSnapshot(book,["O'Brien"],{},token,signal)).rejects.toThrow(message);
  }
});

it("rejects partial permission, expired access and denied workbooks without automatic retries",async()=>{
  vi.stubGlobal("google",{accounts:{oauth2:{initTokenClient:(config:{callback:(arg:unknown)=>void})=>({
    requestAccessToken:()=>config.callback({scope:"openid email",access_token:"partial",expires_in:10}),
  })}}});
  await expect(requestSheetsAccess("synthetic",signal)).rejects.toThrow("lesetilgang");
  await expect(readSnapshot(book,["O'Brien"],{},{...token,expires:0},signal)).rejects.toMatchObject({reconnect:true});
  expect(fetchMock).not.toHaveBeenCalled();
  respond({},403);
  await expect(readSnapshot(book,["O'Brien"],{},token,signal)).rejects.toThrow("Mangler tilgang");
  expect(fetchMock).toHaveBeenCalledTimes(1);
});
