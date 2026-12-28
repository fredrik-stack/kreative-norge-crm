import {describe,expect,it} from "vitest";
import {formatTagInput,parseTagInput} from "./tagInput";

describe("Editor tag input",()=>{
  it("preserves previously selected names and only splits typed separators",()=>{
    const tags=['Jazz, blues','Nord; sør','A "quote"'];
    expect(parseTagInput(formatTagInput(tags))).toEqual(tags);
    expect(parseTagInput("festival, arrangør, Nord-Norge ,festival, FESTIVAL, ")).toEqual(["festival","arrangør","Nord-Norge"]);
    expect(parseTagInput("  , ")).toEqual([]);
  });
});
