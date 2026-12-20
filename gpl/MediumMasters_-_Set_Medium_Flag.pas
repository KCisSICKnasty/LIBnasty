{
  Convert a plugin to a medium master (for the MediumMasters F4SE plugin, Fallout 4 OG), keeping the lower 4 hex digits
  of each FormID where possible. Adapted from Exo-ESLifier v3 (priority version, by PJM and eXo), with the IOVR baking
  of eXoFilenameOverride.

  A medium master shares load-order slot FD with up to 255 others; its records get FormIDs FDxxyyyy, so each record's
  object ID must be 0001-FFFF (65,535 records). The medium flag is TES4 record flag 0x400 (Starfield's).

  Run it on the WHOLE plugin (select the plugin itself), with every plugin that has it as a master loaded too: their
  overrides and references are updated along with it. Then save all changed plugins.

  Refused: a plugin that is ESL-flagged (xEdit loads it as a light plugin, where a record above $FFF has no valid
  load-order FormID: remove the flag, save, restart xEdit, run again).
  New worldspaces are fine: MediumMasters.dll loads their terrain, precombines and previs for medium plugins.

  Who gets a slot, in this order (see Rank):
    A. records already at 0x0001-0xFFFF that a save can know (rank 0-2) keep their IDs;
    B. everyone else wants its lower 4 digits, handled by rank, then FormID: 0 = things a save stores by ID (weapons,
       armor, books, placed refs, quests, NPCs, perks, globals...), 1 = object mods, 2 = loose mods, effects, lists,
       outfits, 3 = the rest (keywords, sounds, recipes, statics, naming rules, material swaps, messages...). Rank-3
       records that are already in range compete here too;
    C. records that lost their slot take the lowest free ID from $800 up (then from MinID up).
  Nothing changes until the plan is complete. Records moving to a free ID go first, so every slot is empty when its new
  owner arrives. Every change is written to Edit Scripts\MediumMasters.log (replaced on each run): a header line with
  the date, plugin and counts, then one line per change.

  Dialogue: voice files are named after the INFO's FormID, so a renumbered INFO would play silent. With
  BakeFilenameOverride on (the default), before any ID changes, every INFO in the plugin gets a Filename Override
  (IOVR) of '00' + its current 6-digit ID, replacing any IOVR it had (as eXoFilenameOverride does), and so do its
  overrides in the other loaded plugins. Voice files then keep their names whatever the new IDs are.

  Then: the header version is set to 1.0, Next Object ID to one above the highest object ID in use (MediumMasters
  loads a medium-flagged plugin as a full one when that value is above 010000, so a plugin flagged by accident can't
  lose records), and the medium flag is set.

  Check the log for: NPC_ (FaceGen files are named by FormID), CELL (precombined meshes are named by cell FormID),
  and anything a script or DLL config names by its ID. Renumbered forms are new forms to an existing save.

  FO4Edit does not show the medium flag: it names only the ESM, Optimized, Localized, ESL and Update header flags and
  hides the rest, so the script prints the raw flags value instead (0x400 set = medium). Editing the Record Flags row
  by hand afterwards (ticking ESM or ESL) drops the medium flag; run the script again after that.
}
unit MediumMastersSetMediumFlag;

const
	BakeFilenameOverride = True;    // every INFO gets an IOVR of its current ID before renumbering (see above)
	LogName = 'MediumMasters.log';
	MediumFlag = $400;

var
	Plugin: IInterface;
	PluginName: string;
	All, Reserved, KeepList, MoveList, Map: TStringList;
	nKept, nSame, nMoved, nErr, nIOVR: Integer;
	MinID, MaxUsed: Cardinal;
	HasCELL, IsBroken, SkipPlugins: Boolean;

function Rank(sig: string): Integer;
begin
	if (sig = 'WEAP') or (sig = 'ARMO') or (sig = 'AMMO') or (sig = 'ALCH') or (sig = 'BOOK') or (sig = 'NOTE') or
	   (sig = 'KEYM') or (sig = 'REFR') or (sig = 'ACHR') or (sig = 'QUST') or (sig = 'NPC_') or (sig = 'PERK') or
	   (sig = 'GLOB') or (sig = 'CELL') or (sig = 'LCTN') then Result := 0
	else if sig = 'OMOD' then Result := 1
	else if (sig = 'MISC') or (sig = 'ENCH') or (sig = 'MGEF') or (sig = 'SPEL') or (sig = 'LVLI') or (sig = 'LVLN') or
	   (sig = 'FLST') or (sig = 'RACE') or (sig = 'OTFT') or (sig = 'FACT') then Result := 2
	else Result := 3;
end;

function Key4(id: Cardinal): string;
begin
	Result := IntToHex(id, 4);
end;

function IsReserved(id: Cardinal): Boolean;
begin
	Result := Reserved.IndexOf(Key4(id)) >= 0;
end;

procedure Reserve(id: Cardinal);
begin
	if not IsReserved(id) then Reserved.Add(Key4(id));
	if id > MaxUsed then MaxUsed := id;
end;

// The plugin's header version element, and its value as xEdit shows it ('' if it can't be read). Text, not a
// number: xEdit versions and locales differ in how they hand the float back (a decimal comma, or a string).
function HeaderVersionElement(f: IInterface): IInterface;
begin
	Result := ElementByPath(ElementByIndex(f, 0), 'HEDR\Version');
	if not Assigned(Result) then Result := ElementByPath(ElementByIndex(f, 0), 'HEDR - Header\Version');
end;

function HeaderVersionText(f: IInterface): string;
var
	el: IInterface;
begin
	Result := '';
	el := HeaderVersionElement(f);
	if Assigned(el) then Result := Trim(GetEditValue(el));
end;

function NextObjectIDElement(f: IInterface): IInterface;
begin
	Result := ElementByPath(ElementByIndex(f, 0), 'HEDR\Next Object ID');
	if not Assigned(Result) then Result := ElementByPath(ElementByIndex(f, 0), 'HEDR - Header\Next Object ID');
end;

function RecordFlags(f: IInterface): Cardinal;
begin
	Result := GetElementNativeValues(ElementByIndex(f, 0), 'Record Header\Record Flags');
end;

// eXoFilenameOverride: IOVR = '00' + the INFO's current 6-digit ID, replacing any IOVR it has
procedure SetIOVR(e: IInterface);
var
	iovr: IInterface;
	val: string;
begin
	val := '00' + IntToHex(GetLoadOrderFormID(e) and $FFFFFF, 6);
	iovr := ElementBySignature(e, 'IOVR');
	if not Assigned(iovr) then
		iovr := Add(e, 'IOVR', True);
	if Assigned(iovr) then begin
		SetEditValue(iovr, val);
		Inc(nIOVR);
	end else
		AddMessage('Warning: could not add a Filename Override to ' + Name(e) + ', its voice files will need renaming');
end;

// Every INFO in the plugin, and their overrides in the other loaded plugins
procedure BakeIOVRs;
var
	i, j: Integer;
	r, ovr: IInterface;
begin
	for i := 0 to RecordCount(Plugin) - 1 do begin
		r := RecordByIndex(Plugin, i);
		if Signature(r) <> 'INFO' then Continue;
		SetIOVR(r);
		if IsMaster(r) then
			for j := 0 to OverrideCount(r) - 1 do begin
				ovr := OverrideByIndex(r, j);
				if IsEditable(ovr) then SetIOVR(ovr)
				else AddMessage('Warning: ' + Name(ovr) + ' cannot be edited; its IOVR was not set');
			end;
	end;
end;

function Initialize: Integer;
begin
	All := TStringList.Create;
	Reserved := TStringList.Create; Reserved.Sorted := True;
	KeepList := TStringList.Create;
	MoveList := TStringList.Create;
	Map := TStringList.Create;
	HasCELL := False; IsBroken := False; SkipPlugins := False;
	MinID := 1;
	MaxUsed := 0;
	Result := 0;
end;

function Process(e: IInterface): Integer;
var
	pFile: IInterface;
begin
	Result := 0;
	pFile := GetFile(e);
	if not Assigned(Plugin) then begin
		Plugin := pFile;
		PluginName := GetFileName(Plugin);
		if GetIsESL(Plugin) then begin
			AddMessage('Warning: Plugin ' + PluginName + ' is flagged ESL. To make it medium, remove the ESL flag, save,' +
				' restart xEdit and run this again.');
			Plugin := nil; Result := 1; Exit;
		end;
		if HeaderVersionText(Plugin) = '' then begin
			AddMessage('Error: could not read the header version of ' + PluginName + ', nothing changed. Check File Header > HEDR > Version.');
			Plugin := nil; Result := 1; Exit;
		end;
		// A plugin with no masters can't use IDs below $800 in xEdit
		if MasterCount(Plugin) = 0 then MinID := $800;
	end else if not Equals(pFile, Plugin) then begin
		if not SkipPlugins then
			AddMessage('Warning: Only one plugin at a time. Only ' + PluginName + ' is processed');
		SkipPlugins := True;
		Exit;
	end;
	if Signature(e) = 'TES4' then Exit;                   // the file header is not a record to renumber
	if not IsMaster(e) then Exit;                         // overrides keep their master's FormID
	if IsInjected(e) then Exit;                           // injected records live in a master's ID range
	if Signature(e) = 'CELL' then HasCELL := True;
	All.AddObject(IntToStr(Rank(Signature(e))) + IntToHex(FormID(e) and $FFFFFF, 6), TObject(e));
end;

function ChangeID(e: IInterface; id: Cardinal; how: string): Boolean;
var
	OldID, NewID: Cardinal;
	j: Integer;
	r, holder: IInterface;
	list: TList;
begin
	Result := False;
	OldID := GetLoadOrderFormID(e);
	NewID := (OldID and $FF000000) or id;
	holder := RecordByFormID(Plugin, (FixedFormID(e) and $FF000000) or id, False);
	if Assigned(holder) then begin
		AddMessage('Error: ' + IntToHex(id, 4) + ' is still taken by ' + Name(holder) + ', so ' + Name(e) + ' was not changed');
		IsBroken := True; Inc(nErr); Exit;
	end;
	Result := True;
	// overrides in other loaded plugins first
	list := TList.Create;
	for j := 0 to OverrideCount(e) - 1 do list.Add(OverrideByIndex(e, j));
	for j := 0 to list.Count - 1 do SetLoadOrderFormID(ObjectToElement(list[j]), NewID);
	list.Free;
	// references (stop if one can't be changed, instead of looping forever)
	while ReferencedByCount(e) > 0 do begin
		r := ReferencedByIndex(e, 0);
		if not CompareExchangeFormID(r, OldID, NewID) then begin
			AddMessage('Error: could not update the reference to ' + IntToHex(OldID, 8) + ' in ' + Name(r));
			Result := False;
			Break;
		end;
	end;
	SetLoadOrderFormID(e, NewID);
	Map.Add(IntToHex(OldID and $FFFFFF, 6) + ' -> ' + IntToHex(id, 6) + '  ' + how + '  ' + Signature(e) + '  ' + EditorID(e));
	if not Result then begin
		AddMessage('Error: ' + Signature(e) + ' ' + IntToHex(OldID, 8) + ' only partially converted to ' + IntToHex(NewID, 8));
		IsBroken := True; Inc(nErr);
	end;
end;

function Finalize: Integer;
var
	i: Integer;
	e, el: IInterface;
	fid, slot, cursor, cursorLow, flags: Cardinal;
begin
	Result := 0;
	if not Assigned(Plugin) then Exit;
	All.Sort;   // rank, then FormID

	// A. in-range records a save can know keep their IDs
	for i := 0 to All.Count - 1 do begin
		e := ObjectToElement(All.Objects[i]);
		fid := FormID(e) and $FFFFFF;
		if (fid >= 1) and (fid <= $FFFF) and (Rank(Signature(e)) < 3) then Reserve(fid);
	end;
	// B. everyone else wants its lower 4 digits
	for i := 0 to All.Count - 1 do begin
		e := ObjectToElement(All.Objects[i]);
		fid := FormID(e) and $FFFFFF;
		if (fid >= 1) and (fid <= $FFFF) and (Rank(Signature(e)) < 3) then Continue;
		slot := fid and $FFFF;
		if (slot >= MinID) and not IsReserved(slot) then begin
			Reserve(slot);
			KeepList.AddObject(Key4(slot), All.Objects[i]);
		end else
			MoveList.AddObject('', All.Objects[i]);
	end;
	// C. the rest take free IDs, $800 up first, then MinID up
	cursor := $800; cursorLow := MinID;
	for i := 0 to MoveList.Count - 1 do begin
		while (cursor <= $FFFF) and IsReserved(cursor) do Inc(cursor);
		if cursor <= $FFFF then begin slot := cursor; Inc(cursor); end
		else begin
			while (cursorLow < $800) and IsReserved(cursorLow) do Inc(cursorLow);
			if cursorLow >= $800 then begin
				AddMessage('Error: no free FormIDs left, the plugin has too many records for a medium master (65,535)');
				IsBroken := True; Inc(nErr); Break;
			end;
			slot := cursorLow; Inc(cursorLow);
		end;
		Reserve(slot);
		MoveList[i] := Key4(slot);
	end;

	if not IsBroken then begin
		// dialogue: every INFO keeps its current voice file names, before any ID changes
		if BakeFilenameOverride then BakeIOVRs;
		// apply: moves to free IDs first (this empties the slots the keepers want), then the keepers
		for i := 0 to MoveList.Count - 1 do begin
			e := ObjectToElement(MoveList.Objects[i]);
			slot := StrToInt('$' + MoveList[i]);
			AddMessage('Moved: ' + Signature(e) + ' ' + EditorID(e) + ' ' + IntToHex(FormID(e) and $FFFFFF, 6) + ' -> ' + IntToHex(slot, 4));
			if ChangeID(e, slot, 'moved') then Inc(nMoved);
		end;
		for i := 0 to KeepList.Count - 1 do begin
			e := ObjectToElement(KeepList.Objects[i]);
			slot := StrToInt('$' + KeepList[i]);
			if (FormID(e) and $FFFFFF) = slot then Inc(nSame)
			else if ChangeID(e, slot, 'kept digits') then Inc(nKept);
		end;
	end;

	Map.Insert(0, '; ' + DateTimeToStr(Now) + '  ' + PluginName + ': ' + IntToStr(nKept) + ' kept their lower 4 digits, ' +
		IntToStr(nSame) + ' already in range, ' + IntToStr(nMoved) + ' moved, ' + IntToStr(nIOVR) + ' filename overrides, ' +
		IntToStr(nErr) + ' errors');
	Map.SaveToFile(ProgramPath + 'Edit Scripts\' + LogName);
	AddMessage('Info: ' + IntToStr(nKept) + ' kept their lower 4 digits, ' + IntToStr(nSame) + ' already in range, ' +
		IntToStr(nMoved) + ' moved to a free ID, ' + IntToStr(nIOVR) + ' filename overrides set, ' + IntToStr(nErr) +
		' errors. Log: Edit Scripts\' + LogName);
	if HasCELL then
		AddMessage('Warning: Plugin has new CELL(s). New cells in ESLs break when other mods override them (game bug);' +
			' medium masters sit in the same light-plugin list, so test those cells in game.');

	if IsBroken then
		AddMessage('Error: not everything was converted, so the plugin is not flagged medium. Close xEdit without saving.')
	else begin
		// header version 1.0
		el := HeaderVersionElement(Plugin);
		SetNativeValue(el, 1.0);
		// Next Object ID: one above the highest object ID in use
		if MaxUsed < $7FF then MaxUsed := $7FF;
		el := NextObjectIDElement(Plugin);
		if Assigned(el) then SetNativeValue(el, MaxUsed + 1)
		else AddMessage('Warning: could not find HEDR > Next Object ID; set it to ' + IntToHex(MaxUsed + 1, 6) + ' by hand');
		// medium flag
		flags := RecordFlags(Plugin);
		if (flags and MediumFlag) = 0 then
			SetElementNativeValues(ElementByIndex(Plugin, 0), 'Record Header\Record Flags', flags or MediumFlag);
		flags := RecordFlags(Plugin);
		if (flags and MediumFlag) = 0 then
			AddMessage('Error: the medium flag did not stick (record flags ' + IntToHex(flags, 8) + '). Close xEdit without saving.')
		else
			AddMessage('Success: ' + PluginName + ' is a medium master: record flags ' + IntToHex(flags, 8) +
				' (0x400 is the medium flag; FO4Edit does not display it), header version ' + HeaderVersionText(Plugin) +
				', Next Object ID ' + IntToHex(MaxUsed + 1, 6) + '. Save it and the plugins whose references changed.');
	end;
	All.Free; Reserved.Free; KeepList.Free; MoveList.Free; Map.Free;
end;

end.
