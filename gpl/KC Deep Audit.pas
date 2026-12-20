unit KCDeepAudit;

var
  sl, targets: TStringList;
  errs, links: integer;

procedure Walk(e: IInterface; recLabel, path, ownFile: string);
var
  i: integer;
  s, lf, p: string;
  l: IInterface;
begin
  s := Check(e);
  if s <> '' then begin
    sl.Add('ERR  ' + recLabel + ' | ' + path + ' -> ' + s);
    Inc(errs);
  end;
  l := LinksTo(e);
  if Assigned(l) then begin
    lf := LowerCase(GetFileName(GetFile(l)));
    if (lf <> 'fallout4.esm') and (lf <> ownFile) then begin
      sl.Add('LINK ' + recLabel + ' | ' + path + ' -> ' + GetFileName(GetFile(l)) + ' ' + Signature(l) + ' ' + IntToHex(FixedFormID(l), 8) + ' ' + EditorID(l));
      Inc(links);
    end;
  end;
  for i := 0 to ElementCount(e) - 1 do begin
    p := Name(ElementByIndex(e, i));
    if path <> '' then p := path + '\' + p;
    Walk(ElementByIndex(e, i), recLabel, p, ownFile);
  end;
end;

function Initialize: integer;
var
  i, j: integer;
  f, r: IInterface;
  fn: string;
  flags: cardinal;
begin
  sl := TStringList.Create;
  targets := TStringList.Create;
  targets.LoadFromFile(ProgramPath + 'KC_Check_Targets.txt');
  for i := 0 to targets.Count - 1 do
    targets[i] := LowerCase(Trim(targets[i]));
  errs := 0;
  links := 0;
  for i := 0 to FileCount - 1 do begin
    f := FileByIndex(i);
    fn := LowerCase(GetFileName(f));
    if targets.IndexOf(fn) < 0 then Continue;
    flags := GetElementNativeValues(ElementByIndex(f, 0), 'Record Header\Record Flags');
    sl.Add('FILE ' + GetFileName(f) + ' flags=' + IntToHex(flags, 8) + ' records=' + IntToStr(RecordCount(f)));
    for j := 0 to RecordCount(f) - 1 do begin
      r := RecordByIndex(f, j);
      Walk(r, Signature(r) + ' ' + IntToHex(FixedFormID(r), 8) + ' ' + EditorID(r), '', fn);
    end;
  end;
  sl.Add('ERRORS ' + IntToStr(errs));
  sl.Add('FOREIGNLINKS ' + IntToStr(links));
  sl.SaveToFile(ProgramPath + 'KC_Deep_Audit.txt');
  sl.Free;
  targets.Free;
end;

end.
