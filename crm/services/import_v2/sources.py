"""Bounded, offline source parsing. No formula evaluation, matching or CRM writes."""
import csv
import io
import json
from pathlib import PurePosixPath
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from . import schema

MAX_ROWS=5000
MAX_COLUMNS=80
MAX_CELL=8000
MAX_EXPANDED=50*1024*1024
MAX_TEXT_BYTES=20*1024*1024
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}

class SourceError(Exception):
    def __init__(self, code, **detail):
        # Keep raw values out of logs and the stable API code.
        super().__init__(code)
        self.detail = detail


def _column(index):
    letters = ""
    while index:
        index, remainder = divmod(index-1, 26)
        letters = chr(65+remainder) + letters
    return letters


def _headers(rows, trim_empty):
    headers = [str(v).strip() for v in rows[0]]
    if len(headers) > MAX_COLUMNS:
        raise SourceError("SOURCE_COLUMN_LIMIT")
    if any(len(v) > 160 for v in headers):
        raise SourceError("SOURCE_HEADER_LIMIT")
    if trim_empty:
        # All cells have already passed XML, formula and size checks. Discard
        # only a contiguous, truly empty suffix. Never compact interior holes.
        width = max((n for row in rows for n, value in enumerate(row, 1) if value != ""), default=0)
        headers = headers[:width] + [""] * max(0, width - len(headers))
    seen = {}
    for index, name in enumerate(headers, 1):
        if not name:
            raise SourceError("SOURCE_HEADERS_REQUIRED_UNIQUE", columns=[_column(index)])
        if name in seen:
            raise SourceError("SOURCE_HEADERS_REQUIRED_UNIQUE", columns=[seen[name], _column(index)], duplicate=name)
        seen[name] = _column(index)
    return headers

def _xml(data):
 if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():raise SourceError('XML_DECLARATION_FORBIDDEN')
 try:return ET.fromstring(data)
 except ET.ParseError:raise SourceError('INVALID_XLSX_XML') from None

def _table(rows,physical_rows=None,*,trim_empty=False):
 if not rows:return {'headers':[],'rows':[]}
 headers=_headers(rows,trim_empty)
 result=[]
 for index,row in enumerate(rows[1:],1):
  number=physical_rows[index] if physical_rows else index+1
  if index>MAX_ROWS:raise SourceError('SOURCE_ROW_LIMIT')
  if len(row)>len(headers) and any(row[len(headers):]):raise SourceError('SOURCE_EXTRA_CELLS')
  if any(len(str(v))>MAX_CELL for v in row):raise SourceError('SOURCE_CELL_LIMIT')
  values=dict(zip(headers,row+['']*max(0,len(headers)-len(row))))
  if any(str(v).strip() for v in values.values()):result.append({'row':number,'values':values})
 return {'headers':headers,'rows':result}

def inspect(content,format):
 if format=='GOOGLE_SHEET':
  from .sheets import inspect_copy
  return inspect_copy(content)
 if format=='CSV':
  try:
   text=content.decode('utf-8-sig')
   try:dialect=csv.Sniffer().sniff(text[:8192],delimiters=',;\t')
   except csv.Error:dialect=csv.excel
   return {'format':'CSV','contract':None,'sheets':{'CSV':_table(list(__import__('itertools').islice(csv.reader(io.StringIO(text),dialect),MAX_ROWS+3)))}}
  except (UnicodeError,csv.Error):raise SourceError('INVALID_CSV') from None
 if format!='XLSX':raise SourceError('UNSUPPORTED_SOURCE_FORMAT')
 try:
  with zipfile.ZipFile(io.BytesIO(content)) as archive:
   infos=archive.infolist();names=[i.filename for i in infos]
   if len(infos)>128 or len(names)!=len(set(names)) or sum(i.file_size for i in infos)>MAX_EXPANDED or any(i.flag_bits&1 for i in infos):raise SourceError('UNSAFE_XLSX_ARCHIVE')
   if any('vbaProject' in n or 'externalLinks/' in n or '..' in PurePosixPath(n).parts or n.startswith('/') for n in names):raise SourceError('UNSAFE_XLSX_ARCHIVE')
   for n in names:
    if n.endswith('.rels') and any(r.attrib.get('TargetMode')=='External' for r in _xml(archive.read(n))):raise SourceError('XLSX_EXTERNAL_RELATIONSHIP')
   workbook=_xml(archive.read('xl/workbook.xml'));rels=_xml(archive.read('xl/_rels/workbook.xml.rels'))
   targets={r.attrib['Id']:r.attrib['Target'] for r in rels}
   strings=[]
   if 'xl/sharedStrings.xml' in names:
    strings=[''.join(n.text or '' for n in item.findall('.//m:t',NS)) for item in _xml(archive.read('xl/sharedStrings.xml'))]
   contract=None
   if 'docProps/core.xml' in names:
    identifiers=[n.text for n in _xml(archive.read('docProps/core.xml')).iter() if n.tag=='{http://purl.org/dc/elements/1.1/}identifier']
    if len(identifiers)>1:raise SourceError('AMBIGUOUS_PACKAGE_VERSION')
    contract=identifiers[0] if identifiers else None
   result={};text_bytes=0
   sheets=workbook.findall('m:sheets/m:sheet',NS)
   if len(sheets)>20:raise SourceError('SOURCE_SHEET_LIMIT')
   for sheet in sheets:
    name=sheet.attrib['name']
    if name in result:raise SourceError('SOURCE_DUPLICATE_SHEET')
    target=targets[sheet.attrib['{'+NS['r']+'}id']]
    path=target.lstrip('/') if target.startswith('/') else 'xl/'+target
    if '..' in PurePosixPath(path).parts or not path.startswith('xl/worksheets/'):raise SourceError('XLSX_INVALID_SHEET_PATH')
    rows=[];physical_rows=[];previous_number=0
    for row in _xml(archive.read(path)).findall('m:sheetData/m:row',NS):
     try:number=int(row.attrib.get('r',previous_number+1))
     except ValueError:raise SourceError('XLSX_INVALID_ROW_NUMBER') from None
     if not previous_number<number<=1048576:raise SourceError('XLSX_INVALID_ROW_NUMBER')
     previous_number=number
     if len(rows)>MAX_ROWS:raise SourceError('SOURCE_ROW_LIMIT')
     values=[];seen_columns=set()
     for cell in row.findall('m:c',NS):
      ref=cell.attrib.get('r','');letters=''.join(c for c in ref if c.isalpha());index=0
      for char in letters:index=index*26+ord(char.upper())-64
      if not 1<=index<=MAX_COLUMNS:raise SourceError('SOURCE_COLUMN_LIMIT')
      if index in seen_columns or ''.join(c for c in ref if c.isdigit())!=str(number):raise SourceError('XLSX_INVALID_CELL_REFERENCE')
      seen_columns.add(index)
      values+=['']*max(0,index-len(values))
      raw=cell.findtext('m:v',default='',namespaces=NS)
      if cell.find('m:f',NS) is not None:raise SourceError('XLSX_FORMULA_REQUIRES_VALUES')
      if cell.attrib.get('t')=='s':value=strings[int(raw)]
      elif cell.attrib.get('t')=='inlineStr':value=''.join(n.text or '' for n in cell.findall('.//m:t',NS))
      elif cell.attrib.get('t')=='b':
       if raw not in ('','0','1'):raise SourceError('XLSX_INVALID_BOOLEAN')
       value='true' if raw=='1' else 'false' if raw=='0' else ''
      else:value=raw
      # Shared-string references can expand far beyond ZIP/XML size. Bound
      # logical source text too, before revision JSON can amplify it.
      text_bytes+=len(value.encode('utf-8'))
      if text_bytes>MAX_TEXT_BYTES:raise SourceError('SOURCE_TEXT_LIMIT')
      values[index-1]=value
     rows.append(values);physical_rows.append(number)
    try:
     result[name]=_table(rows,physical_rows,trim_empty=contract!=schema.VERSION)
    except SourceError as exc:
     if exc.detail:exc.detail["sheet"]=name
     raise
   return {'format':'XLSX','contract':contract,'sheets':result}
 except (zipfile.BadZipFile,KeyError,ValueError,IndexError,OverflowError):raise SourceError('INVALID_XLSX') from None

def template():
 """Minimal portable OOXML, versioned in dc:identifier. Same schema as validator."""
 out=io.BytesIO()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'+''.join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'%i for i in range(1,5))+'</Types>')
  z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/><Relationship Id="r2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>')
  z.writestr('docProps/core.xml','<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier>'+schema.VERSION+'</dc:identifier></cp:coreProperties>')
  z.writestr('xl/workbook.xml','<workbook xmlns="'+NS['m']+'" xmlns:r="'+NS['r']+'"><sheets>'+''.join('<sheet name="'+escape(name)+'" sheetId="%d" r:id="r%d"/>'%(i,i) for i,name in enumerate(schema.SHEETS,1))+'</sheets></workbook>')
  z.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join('<Relationship Id="r%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet%d.xml"/>'%(i,i) for i in range(1,5))+'</Relationships>')
  for i,fields in enumerate(schema.SHEETS.values(),1):
   cells=''.join('<c r="'+chr(65+n)+'1" t="inlineStr"><is><t>'+escape(field)+'</t></is></c>' for n,field in enumerate(fields))
   z.writestr('xl/worksheets/sheet%d.xml'%i,'<worksheet xmlns="'+NS['m']+'"><sheetData><row r="1">'+cells+'</row></sheetData></worksheet>')
 return out.getvalue()
