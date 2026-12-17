unit userscript;

var
  sl: TStringList;
  targets: TStringList;
  errs: integer;
  warns: integer;
  recs: integer;

procedure Process(e: IInterface);
var
  s: string;
  fid: cardinal;
begin
  Inc(recs);
  s := Check(e);
  if s <> '' then begin
    sl.Add(Name(e) + ' -> ' + s);
    Inc(errs);
  end;
  fid := GetLocalFormID(e);
  if (fid >= $800) and (fid <= $FFF) then
  else if fid <> 0 then begin
    sl.Add(Name(e) + ' FormID out of ESL range: ' + IntToHex(fid, 8));
    Inc(warns);
  end;
end;

function Initialize: integer;
var
  i, j: integer;
  f, r: IInterface;
  fn: string;
  hdr: IInterface;
  flags: cardinal;
begin
  sl := TStringList.Create;
  targets := TStringList.Create;
  if FileExists(ProgramPath + 'KC_Check_Targets.txt') then begin
    targets.LoadFromFile(ProgramPath + 'KC_Check_Targets.txt');
    for i := 0 to targets.Count - 1 do
      targets[i] := LowerCase(Trim(targets[i]));
  end;
  errs := 0;
  warns := 0;
  recs := 0;
  for i := 0 to FileCount - 1 do begin
    f := FileByIndex(i);
    fn := LowerCase(GetFileName(f));
    if (Pos('fallout4', fn) = 1) or (Pos('dlc', fn) = 1) then Continue;
    if not Wanted(fn) then Continue;
    hdr := RecordBySignature(f, 'TES4');
    flags := 0;
    if Assigned(hdr) then
      flags := GetElementNativeValues(hdr, 'Record Header\Record Flags');
    sl.Add('PLUGIN|' + GetFileName(f) + '|ESL|' + BoolToStr((flags and $200) <> 0, True) + '|RECORDS|' + IntToStr(RecordCount(f)));
    for j := 0 to RecordCount(f) - 1 do begin
      r := RecordByIndex(f, j);
      Process(r);
    end;
  end;
  Result := 0;
end;

function Wanted(fn: string): boolean;
begin
  if targets.Count > 0 then begin
    Result := targets.IndexOf(fn) >= 0;
    Exit;
  end;
  Result := not ((Pos('fallout4', fn) = 1) or (Pos('dlc', fn) = 1) or (Pos('cc', fn) = 1) or (Pos('unofficial', fn) = 1) or (Pos('ppf', fn) = 1) or (Pos('prp', fn) = 1) or (Pos('3dnpc', fn) = 1));
end;

procedure Finalize;
var
  logPath: string;
begin
  logPath := 'F:\Claude\Staging\xEdit_Sandbox\Logs\KC_Check_Plugins.txt';
  sl.Add('ERRORS ' + IntToStr(errs));
  sl.Add('WARNINGS ' + IntToStr(warns));
  sl.SaveToFile(logPath);
  sl.Free;
  targets.Free;
end;

end.