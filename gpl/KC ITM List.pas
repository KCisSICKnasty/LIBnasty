unit KCITMList;

var
  sl, targets: TStringList;

function CA(c: integer): string;
begin
  Result := IntToStr(c);
  if c = ctIdenticalToMaster then Result := 'ITM'
  else if c = ctIdenticalToMasterWinsConflict then Result := 'ITM-WINS'
  else if c = ctOverride then Result := 'OVERRIDE'
  else if c = ctConflictWins then Result := 'WINS'
  else if c = ctConflictLoses then Result := 'LOSES'
  else if c = ctOnlyOne then Result := 'ONLYONE'
  else if c = ctMaster then Result := 'MASTER';
end;

function Initialize: integer;
var
  i, j, k, itm: integer;
  f, r, m, prev: IInterface;
  fn, owners: string;
begin
  sl := TStringList.Create;
  targets := TStringList.Create;
  targets.LoadFromFile(ProgramPath + 'KC_Check_Targets.txt');
  for i := 0 to targets.Count - 1 do
    targets[i] := LowerCase(Trim(targets[i]));
  itm := 0;
  for i := 0 to FileCount - 1 do begin
    f := FileByIndex(i);
    fn := LowerCase(GetFileName(f));
    if targets.IndexOf(fn) < 0 then Continue;
    sl.Add('FILE ' + GetFileName(f) + ' records=' + IntToStr(RecordCount(f)));
    for j := 0 to RecordCount(f) - 1 do begin
      r := RecordByIndex(f, j);
      if IsMaster(r) then Continue;
      m := MasterOrSelf(r);
      owners := GetFileName(GetFile(m));
      for k := 0 to OverrideCount(m) - 1 do
        owners := owners + ' > ' + GetFileName(GetFile(OverrideByIndex(m, k)));
      sl.Add(CA(ConflictThisForMainRecord(r)) + ' ' + Signature(r) + ' ' + IntToHex(FixedFormID(r), 8) + ' ' + EditorID(r) + ' | ' + owners);
      if ConflictThisForMainRecord(r) = ctIdenticalToMaster then Inc(itm);
    end;
  end;
  sl.Add('ITMS ' + IntToStr(itm));
  sl.SaveToFile(ProgramPath + 'KC_ITM.txt');
  sl.Free;
  targets.Free;
end;

end.
