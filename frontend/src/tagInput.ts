/** Only editor input uses commas. Package strings keep their semicolon grammar. */
export function formatTagInput(tags:readonly string[]) {
  return tags.map(tag=>/[",]/.test(tag)?'"'+tag.replace(/"/g,'""')+'"':tag).join(", ");
}

export function parseTagInput(text:string) {
  const result=new Map<string,string>();
  let value="", quoted=false;
  function add() {
    const name=value.trim();
    const key=name.normalize("NFC").toLocaleLowerCase("nb");
    if(key&&!result.has(key)) result.set(key,name);
    value="";
  }
  for(let i=0;i<text.length;i++) {
    const c=text[i];
    if(c==='"'&&(quoted||!value.trim())) {
      if(quoted&&text[i+1]==='"'){value+='"';i++;}
      else quoted=!quoted;
    } else if(c===","&&!quoted) add();
    else value+=c;
  }
  add();
  return [...result.values()];
}
