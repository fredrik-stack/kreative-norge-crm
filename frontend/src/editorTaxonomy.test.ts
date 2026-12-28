import {expect,it} from "vitest";
import {filterSubcategoriesForCategory,importCategorySlug,sortedCategories} from "./editorTaxonomy";

it("resolves a single category by name or slug and ignores legacy labels and wrong parents",()=>{
  const music={name:"Musikk",slug:"musikk"};
  const literature={name:"Litteratur",slug:"litteratur"};
  expect(sortedCategories([literature,music,{...music,name:"jazz"},music])).toEqual([music,literature]);
  expect(importCategorySlug("Musikk")).toBe("musikk");
  expect(importCategorySlug(["Musikk","musikk"])).toBe("musikk");
  expect(importCategorySlug(["Musikk","film"])).toBeUndefined();
  const item={category:music,name:"Konsertarrangører",slug:"konsertarrangrer"};
  const artist={...item,name:"Artister & Band",slug:"artister-band"};
  expect(filterSubcategoriesForCategory([item,item,artist,{...item,name:"jazz"},
    {...item,name:"Musikere",category:literature}],importCategorySlug("Musikk")!)).toEqual([artist,item]);
});
