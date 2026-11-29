import {afterEach,describe,expect,it,vi} from "vitest";
import {finishImageTiming,measureImageTiming} from "./imageTiming";
afterEach(()=>{vi.unstubAllEnvs();vi.unstubAllGlobals();});
describe("image confirmation timing",()=>{
 it("is disabled by default and never accepts arbitrary names",()=>{const measure=vi.fn();vi.stubGlobal("performance",{now:()=>5,measure});vi.stubEnv("VITE_IMAGE_TIMING_ENABLED","");finishImageTiming("approval",0);expect(measure).not.toHaveBeenCalled();vi.stubEnv("VITE_IMAGE_TIMING_ENABLED","true");finishImageTiming("https://secret.test",0);expect(measure).not.toHaveBeenCalled();});
 it("records only fixed name and timing, preserving result",async()=>{const measure=vi.fn();vi.stubGlobal("performance",{now:()=>10,measure});vi.stubEnv("VITE_IMAGE_TIMING_ENABLED","true");expect(await measureImageTiming("approval",async()=>"synthetic-value")).toBe("synthetic-value");expect(measure).toHaveBeenCalledWith("image_confirmation_approval",{start:10,duration:0});expect(JSON.stringify(measure.mock.calls)).not.toContain("synthetic-value");});
 it("preserves original failure without storing its message",async()=>{const measure=vi.fn();vi.stubGlobal("performance",{now:()=>10,measure});vi.stubEnv("VITE_IMAGE_TIMING_ENABLED","true");await expect(measureImageTiming("completion",async()=>{throw new Error("synthetic-secret");})).rejects.toThrow("synthetic-secret");expect(JSON.stringify(measure.mock.calls)).not.toContain("secret");});
});
