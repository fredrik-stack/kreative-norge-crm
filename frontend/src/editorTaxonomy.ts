import contract from "./editorTaxonomyContract.json";

const CATEGORY_NAME_TO_SLUG:Record<string,string>=Object.fromEntries(
  Object.entries(contract).map(([key,item])=>[item.name,key]));
const ALLOWED_SUBCATEGORY_NAMES_BY_CATEGORY:Record<string,string[]>=Object.fromEntries(
  Object.entries(contract).map(([key,item])=>[key,item.children]));

export function sortedCategories<T extends { slug: string; name: string }>(categories: T[]) {
  return Object.entries(CATEGORY_NAME_TO_SLUG).flatMap(([name, slug]) => {
    const item = categories.find(c=>c.name===name && c.slug===slug);
    return item ? [item] : [];
  });
}

export function sortedTags<T extends { name: string }>(tags: T[]) {
  return [...tags].sort((left, right) => left.name.localeCompare(right.name, "nb"));
}

export function filterSubcategoriesForCategory<T extends { slug: string; name: string; category: { slug: string; name: string } }>(
  subcategories: T[],
  categorySlug: string,
) {
  const allowed = ALLOWED_SUBCATEGORY_NAMES_BY_CATEGORY[categorySlug];
  if (!Array.isArray(allowed)) return [];
  return allowed.flatMap(name=>{
    // Existing canonical IDs have different Norwegian slug transliterations.
    const item=subcategories.find(c=>c.category.slug===categorySlug &&
      getAllowedCategorySlugByName(c.category.name)===categorySlug && normalizeSubcategoryName(c.name)===name);
    return item ? [{...item,name}] : [];
  });
}

export function getAllowedCategorySlugByName(name: string) {
  return CATEGORY_NAME_TO_SLUG[name as keyof typeof CATEGORY_NAME_TO_SLUG] ?? null;
}

function normalizeSubcategoryName(name: string) {
  if (name === "Artister & band") return "Artister & Band";
  return name;
}

/** Same rule as import_v2.rules.category_slug, including multi-valued sources. */
export function importCategorySlug(value:unknown):string|undefined {
  if(Array.isArray(value)){
    const slugs=new Set(value.map(importCategorySlug));
    return slugs.size===1 ? [...slugs][0] : undefined;
  }
  if(typeof value!=="string")return;
  return Object.keys(contract).find(slug=>value===slug||CATEGORY_NAME_TO_SLUG[value]===slug);
}
