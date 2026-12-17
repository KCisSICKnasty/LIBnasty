import argparse
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def digest(path):
    value=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024*1024),b''):value.update(chunk)
    return value.hexdigest()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--setup',required=True,type=Path)
    parser.add_argument('--target',required=True,action='append')
    parser.add_argument('--timeout',type=int,default=300)
    parser.add_argument('--resource',action='append',default=[])
    parser.add_argument('--require-plugin',action='append',default=[])
    parser.add_argument('--rj-report',type=Path)
    args=parser.parse_args()
    if sys.platform!='win32':raise RuntimeError('Run with installed Windows Python')
    setup=args.setup.resolve()
    if not setup.is_relative_to(ROOT.resolve()):raise ValueError('Setup must be inside Claude workspace')
    data=setup/'Data';plugins=setup/'plugins.txt';exe=setup/'Tool/FO4Edit.exe'
    if not data.is_dir() or not exe.is_file() or not plugins.is_file():raise ValueError('Incomplete isolated setup')
    targets=[name.lower() for name in args.target]
    if len(targets)!=len(set(targets)) or any(not re.fullmatch(r'[^/\\:*?"<>|]+\.(?:esp|esm|esl)',name) for name in targets):raise ValueError('Invalid target filename')
    names=[line.strip().lstrip('*') for line in plugins.read_text(encoding='utf-8-sig').splitlines() if line.strip() and not line.startswith('#')]
    active={line.strip()[1:].lower() for line in plugins.read_text(encoding='utf-8-sig').splitlines() if line.strip().startswith('*')}
    if not set(targets)<=active:raise ValueError('Targets must be explicitly enabled with * in the isolated plugin list')
    if not set(targets)<=set(n.lower() for n in names):raise ValueError('Target not in isolated plugin list')
    if any(Path(name).name!=name or not (data/name).is_file() for name in names):raise ValueError('Plugin list source missing or invalid')
    import struct
    sys.path.insert(0,str(ROOT/'MERGEnasty/src'))
    from mergenasty.esp.binary import load_plugin
    declared={name.lower() for name in names}
    required={name.lower() for name in args.require_plugin}
    rj_dependencies={}
    if args.rj_report:
        rows=json.loads(args.rj_report.read_text(encoding='utf-8-sig'))['plugins']
        lookup={row['plugin'].lower():row for row in rows}
        for target in targets:
            if target not in lookup:raise ValueError('Target absent from RJ report: '+target)
            details=lookup[target]['details']
            section=details.split('-> DEPENDENCIES:',1)
            dependencies=[]
            if len(section)==2:
                for line in section[1].splitlines()[1:]:
                    if '->' in line or line.startswith('==='):break
                    match=re.fullmatch(r'\s*(.+\.(?:esp|esm|esl))\s+\[([^\]]+)\]\s*',line,re.IGNORECASE)
                    if match:dependencies.append(match.group(1).strip())
                    elif line.strip():raise ValueError('Unparsed RJ dependency: '+line)
            rj_dependencies[target]=dependencies
            required.update(name.lower() for name in dependencies)
    missing_required=required-active
    if missing_required:raise ValueError('Required dependent plugins must be enabled: '+', '.join(sorted(missing_required)))
    for name in names:
        with (data/name).open('rb') as stream:
            header=stream.read(24)
            plugin=load_plugin(header+stream.read(struct.unpack_from('<I',header,4)[0]),name)
        missing=[master for master in plugin.masters if master.lower() not in declared]
        if missing:raise ValueError('Undeclared isolated dependencies for '+name+': '+', '.join(missing))
    jobid=time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]
    folder=setup/'unattended'/jobid;tool=folder/'Tool';scripts=tool/'Edit Scripts'
    scripts.mkdir(parents=True)
    executable=tool/'FO4Edit.exe';shutil.copy2(exe,executable)
    shutil.copy2(plugins,folder/'plugins.txt')
    receipts=[{'file':name,'sha256':digest(data/name),'bytes':(data/name).stat().st_size} for name in names]
    resources=args.resource
    if len({n.lower() for n in resources})!=len(resources) or any(Path(n).name!=n or not n.lower().endswith('.ba2') or not (data/n).is_file() for n in resources):raise ValueError('Invalid resource archive')
    receipts.extend({'file':name,'sha256':digest(data/name),'bytes':(data/name).stat().st_size} for name in resources)
    source_data=data
    data=folder/'Data';data.mkdir()
    for receipt in receipts:
        shutil.copy2(source_data/receipt['file'],data/receipt['file'])
        if digest(data/receipt['file'])!=receipt['sha256']:raise ValueError('Private input copy mismatch')
    (folder/'inputs.json').write_text(json.dumps(receipts,indent=2))
    marker='KC_COMPLETE '+jobid
    predicate=' or '.join("(name = '"+name.replace("'","''")+"')" for name in targets)
    reportpath=folder/'validation-report.txt'
    progressdir=folder/'progress'
    progressdir.mkdir()
    script="""unit KCUnattendedCheck;
const KCMode = 'mode: Silent';
var report: TStringList; errors,totalErrors,checked: integer; ownCount,ownMax,ownCells,fid: cardinal;
procedure Walk(e: IInterface);
var i: integer; message: string;
begin
  message := Check(e);
  if message <> '' then begin
    report.Add(FullPath(e) + ' -> ' + message);
    Inc(errors);
  end;
  for i := 0 to ElementCount(e) - 1 do Walk(ElementByIndex(e,i));
end;
function Initialize: integer;
var i,j: integer; f,r: IInterface; name: string;
begin
  report := TStringList.Create;
  checked := 0;
  totalErrors := 0;
  for i := 0 to FileCount - 1 do begin
    f := FileByIndex(i);
    name := LowerCase(GetFileName(f));
    report.Add('LOADED ' + name);
    if PREDICATE then begin
      errors := 0;
      report.Add('CHECKING ' + name);
      report.SaveToFile('PROGRESSPATH' + name + '-start.txt');
      for j := 0 to RecordCount(f) - 1 do begin
        if ((j mod 100) = 0) or (j >= RecordCount(f) - 100) then begin
          report.Add('PROGRESS ' + IntToStr(j) + ' ' + IntToHex(FormID(RecordByIndex(f,j)),8));
          report.SaveToFile('PROGRESSPATH' + name + '-' + IntToStr(j) + '.txt');
        end;
        Walk(RecordByIndex(f,j));
      end;
      report.Add('RECORDS ' + IntToStr(RecordCount(f)));
      report.Add('ERRORS ' + IntToStr(errors));
      if GetIsEsl(f) then report.Add('ESL_FLAG TRUE') else report.Add('ESL_FLAG FALSE');
      ownCount := 0;
      ownMax := 0;
      ownCells := 0;
      for j := 0 to RecordCount(f) - 1 do begin
        r := RecordByIndex(f,j);
        if IsMaster(r) and not IsInjected(r) then begin
          Inc(ownCount);
          fid := FormID(r) and $FFFFFF;
          if fid > ownMax then ownMax := fid;
          if Signature(r) = 'CELL' then Inc(ownCells);
        end;
      end;
      report.Add('ESL_NEW_RECORDS ' + IntToStr(ownCount));
      report.Add('ESL_MAX_OBJECT_ID ' + IntToHex(ownMax,6));
      report.Add('ESL_NEW_CELLS ' + IntToStr(ownCells));
      if CanBeESL(f) then report.Add('XEDIT_ESL_NATIVE_CAN_BE_ESL TRUE')
      else report.Add('XEDIT_ESL_NATIVE_CAN_BE_ESL FALSE');
      if (ownCount <= $ffe) and (ownMax <= $fff) and not ((ownCells > 0) and GetIsESM(f)) then
        report.Add('XEDIT_ESL_ELIGIBLE_WITHOUT_COMPACTION TRUE')
      else report.Add('XEDIT_ESL_ELIGIBLE_WITHOUT_COMPACTION FALSE');
      totalErrors := totalErrors + errors;
      Inc(checked);
    end;
  end;
  report.Add('TARGETS_CHECKED ' + IntToStr(checked));
  report.Add('TOTAL_ERRORS ' + IntToStr(totalErrors));
  report.Add('MARKER');
  report.SaveToFile('REPORTPATH');
  report.Free;
  Result := 0;
end;
end.
""".replace('PREDICATE',predicate).replace('MARKER',marker).replace('REPORTPATH',str(reportpath).replace("'","''")).replace('PROGRESSPATH',(str(progressdir)+'\\').replace("'","''"))
    if resources:
        import zlib
        from mergenasty.ba2.archive import read_archive
        checks=[];resource_samples=[]
        for resource in resources:
            entries=read_archive((source_data/resource).read_bytes())
            sample=entries[0];expected_crc=f'{zlib.crc32(sample.data)&0xffffffff:08X}'
            export=folder/('resource-sample-'+str(len(resource_samples))+Path(sample.name).suffix)
            texture=sample.data[:4]==b'DDS '
            offset=148 if texture and sample.data[84:88]==b'DX10' else 128 if texture else 0
            resource_samples.append({'archive':resource,'file':sample.name,'export':str(export),'texture':texture,'payload_sha256':hashlib.sha256(sample.data[offset:]).hexdigest()})
            rn=resource.lower().replace("'","''");sn=sample.name.replace('/',chr(92)).lower().replace("'","''")
            checks.append("matched := False; for ri := 0 to containers.Count - 1 do begin if LowerCase(ExtractFileName(containers[ri])) = '"+rn+"' then begin matched := True; assets.Clear; ResourceList(containers[ri], assets); report.Add('RESOURCE_COUNT "+rn+" ' + IntToStr(assets.Count)); if assets.Count <> "+str(len(entries))+" then Inc(totalErrors); crc := IntToHex(wbCRC32Data(ResourceOpenData(containers[ri], '"+sn+"')),8); report.Add('RESOURCE_CRC "+rn+" ' + crc); if crc <> '"+expected_crc+"' then Inc(totalErrors); ResourceCopy(containers[ri], '"+sn+"', '"+str(export).replace("'","''")+"'); report.Add('RESOURCE_LOADED "+rn+"'); end; end; if not matched then begin report.Add('RESOURCE_MISSING "+rn+"'); Inc(totalErrors); end;")
            if texture:checks[-1]=checks[-1].replace("if crc <> '"+expected_crc+"' then Inc(totalErrors); ","")
        script=script.replace('var report: TStringList;', 'var containers,assets: TStringList; ri: integer; matched: boolean; crc: string; report: TStringList;')
        code="containers := TStringList.Create; assets := TStringList.Create; ResourceContainerList(containers);\n"+'\n'.join(checks)+"\nassets.Free; containers.Free;\n"
        script=script.replace("  report.Add('TARGETS_CHECKED '",code+"  report.Add('TARGETS_CHECKED '")
    (scripts/'KC Unattended Check.pas').write_text(script)
    today=(datetime.date.today()-datetime.date(1899,12,30)).days
    (tool/'FO4Script.ini').write_text('[DeveloperMessage]\nVersion=4010508\nLastShownOn='+str(today)+'\n[WhatsNew]\nVersion=4010512\n[Options]\nShowTip=0\n')
    shutil.copy2(tool/'FO4Script.ini',tool/'FO4Edit.ini')
    shutil.copy2(tool/'FO4Script.ini',(folder/'plugins.txt').with_suffix('.fo4viewsettings'))
    (folder/'temp').mkdir()
    logpath=folder/'xedit.log'
    shutil.copy2(executable,tool/'xFOEdit.exe')
    automation_receipt=folder/'claude-automation.json'
    helper=ROOT/'tools/xedit-check.ps1'
    def ps_string(value):return "'"+str(value).replace("'","''")+"'"
    launch_script=folder/'invoke-claude-helper.ps1'
    launch_script.write_text("$ErrorActionPreference = 'Stop'\n$targets = @("+','.join(ps_string(name) for name in targets)+")\n& "+ps_string(helper)+" -PluginsFile "+ps_string(folder/'plugins.txt')+" -DataPath "+ps_string(data)+" -XEdit "+ps_string(tool)+" -Script "+ps_string(scripts/'KC Unattended Check.pas')+" -Targets $targets -TimeoutSec "+str(args.timeout)+" -CompletionFile "+ps_string(reportpath)+" -ReceiptPath "+ps_string(automation_receipt)+" -NativeLogPath "+ps_string(logpath)+" -PseudoESL\n",encoding='utf-8-sig')
    shell=shutil.which('pwsh')
    if not shell:raise RuntimeError('PowerShell 7 is required for the Claude xEdit helper')
    command=[shell,'-NoProfile','-File',str(launch_script)]
    start=time.monotonic();completed_at=None;stop_reason=None;content=''
    with (folder/'stdout.log').open('w') as output:
        process=subprocess.Popen(command,cwd=tool,stdout=output,stderr=subprocess.STDOUT)
        (folder/'launch.json').write_text(json.dumps({'pid':process.pid,'args':command,'read_only_generated_script':True,'automation_helper':str(helper)},indent=2))
        print(json.dumps({'job':jobid,'pid':process.pid,'status':'running'}),flush=True)
        while True:
            if reportpath.exists():
                content=reportpath.read_text(errors='replace')
                if marker in content.splitlines() and completed_at is None:completed_at=time.monotonic()
            if process.poll() is not None:break
            if time.monotonic()-start>=args.timeout+90:
                stop_reason='read-only worker timed out without completed validation';process.terminate();process.wait(timeout=15);break
            time.sleep(0.25)
    changed=[row['file'] for row in receipts if digest(data/row['file'])!=row['sha256'] or digest(source_data/row['file'])!=row['sha256']]
    lines=content.splitlines()
    loaded={line[7:].lower() for line in lines if line.startswith('LOADED ')}
    checked=[line[9:] for line in lines if line.startswith('CHECKING ')]
    totals=[int(line.split()[1]) for line in lines if line.startswith('TOTAL_ERRORS ')]
    complete=marker in lines and sorted(checked)==sorted(targets) and len(totals)==1
    esl_observations={}
    current=None
    for line in lines:
        if line.startswith('CHECKING '):current=line[9:];esl_observations[current]={}
        elif current and line.startswith(('ESL_', 'XEDIT_ESL_')):
            name,value=line.split(' ',1);esl_observations[current][name]=value
    log=logpath.read_text(errors='replace') if logpath.exists() else ''
    load_failures=[line for line in log.splitlines() if any(token in line.lower() for token in ('exception','fatal:','error occured while loading','error occurred while loading','could not be loaded','unexpected (or out of order)','error: record'))]
    missing_native=required-loaded
    if missing_native:load_failures.append('Required dependent plugins not observed in native xEdit: '+', '.join(sorted(missing_native)))
    sample_checks=[]
    for sample in resource_samples if resources else []:
        exported=Path(sample['export'])
        payload=exported.read_bytes() if exported.is_file() else b''
        offset=148 if sample['texture'] and payload[84:88]==b'DX10' else 128 if sample['texture'] else 0
        valid=bool(payload) and (not sample['texture'] or payload[:4]==b'DDS ') and hashlib.sha256(payload[offset:]).hexdigest()==sample['payload_sha256']
        sample_checks.append({'archive':sample['archive'],'file':sample['file'],'payload_match':valid,'export':str(exported)})
        if not valid:load_failures.append('Native exported sample differs: '+sample['archive'])
    resource_loading={name:('RESOURCE_LOADED '+name.lower()) in lines for name in resources}
    if resources and not all(resource_loading.values()):load_failures.append('Requested archives were not all observed loading')
    status='passed' if complete and totals==[0] and not changed and not load_failures else 'failed' if complete else 'incomplete'
    automation=json.loads(automation_receipt.read_text(encoding='utf-8-sig')) if automation_receipt.exists() else None
    if not automation or not automation.get('completed') or not automation.get('worker_exited') or process.returncode!=0:
        status='failed'
        load_failures.append('Claude automation did not confirm completed worker cleanup')
    result={'job':jobid,'status':status,'completed_report':complete,'targets':targets,'total_errors':totals[0] if totals else None,'changed_inputs':changed,'load_failures':load_failures,'process_exit_code':process.returncode,'worker_cleanup':stop_reason or 'Claude helper closed its xEdit worker','duration_seconds':round(time.monotonic()-start,2),'report':str(reportpath),'tool_sha256':digest(executable),'mutating_scripts_supported':False,'no_ui_clicks':False if automation and automation.get('dialogs_acknowledged') else None,'startup_dialog_suppression_verified':bool(automation and automation.get('dialogs_acknowledged')),'automation':automation,'esl_observations':esl_observations,'resource_loading_observed':resource_loading,'native_resource_samples':sample_checks}
    removed=[]
    if not changed:
        import csv
        with (ROOT/'_cleanup-log.csv').open('a',newline='') as cleanup_log:
            writer=csv.writer(cleanup_log)
            for row in receipts:
                candidate=data/row['file'];keeper=source_data/row['file']
                if candidate.suffix.lower() not in ('.esm','.esl') or candidate.is_symlink():
                    continue
                if candidate.stat().st_size!=keeper.stat().st_size:
                    continue
                candidate_sha=digest(candidate)
                keeper_sha=digest(keeper)
                if candidate_sha!=keeper_sha or candidate_sha!=row['sha256']:
                    continue
                writer.writerow([datetime.datetime.now().isoformat(),'delete-exact-duplicate-test-master',str(candidate),str(keeper),candidate_sha,'size+SHA256 rechecked immediately before deletion; worker exited; report retained'])
                cleanup_log.flush()
                candidate.unlink()
                removed.append({'file':row['file'],'bytes':row['bytes'],'sha256':candidate_sha,'kept':str(keeper)})
    result['private_master_copies_removed']=len(removed)
    result['required_plugins']=sorted(required)
    result['required_plugins_observed_loaded']=not missing_native
    result['rj_dependencies']=rj_dependencies
    result['private_master_bytes_removed']=sum(row['bytes'] for row in removed)
    (folder/'master-cleanup.json').write_text(json.dumps(removed,indent=2))
    (folder/'result.json').write_text(json.dumps(result,indent=2));(setup/'latest-unattended.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2),flush=True)
    return 0 if status=='passed' else 1
if __name__=='__main__':raise SystemExit(main())
