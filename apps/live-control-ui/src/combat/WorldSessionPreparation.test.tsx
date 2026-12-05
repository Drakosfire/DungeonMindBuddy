import {render,screen,fireEvent,cleanup} from '@testing-library/react';
import {afterEach,expect,it,vi} from 'vitest';
import {WorldSessionPreparation} from './WorldSessionPreparation';
const api=vi.hoisted(()=>({preview:vi.fn()}));vi.mock('./runEncountersApi',()=>({previewSession:api.preview}));afterEach(()=>{cleanup();vi.resetAllMocks();});
it('shows names and versions and requires explicit scene/encounter choices',async()=>{
 const source={playable_artifact_id:'doc-a',expected_playable_revision:2,expected_playable_work_revision_id:'rev-a',expected_playable_content_sha256:'a'.repeat(64)};
 const template={encounter_id:'template-a',revision:3,digest:'sha256:a'};
 const request={...source,schema_version:'dmb_world_session_create_v1',entry_scene_id:'scene:z-gate',encounters:[{scene_id:'scene:a-landing',template:null},{scene_id:'scene:z-gate',template}]};
 api.preview.mockResolvedValue({request,scenes:[{scene_id:'scene:z-gate',name:'The Gate',encounter_name:'Gate guardians',enemies:['Keeper'],actors_without_starting_hp:['Keeper'],template},{scene_id:'scene:a-landing',name:'The Landing',encounter_name:null,enemies:[],template:null}],excluded_orphan_count:1});
 const changed=vi.fn(), prepare=vi.fn(), review=vi.fn();
 render(<WorldSessionPreparation worldId="elderwyld" source={source} entrySceneId="scene:z-gate" onChange={changed} onPrepareScene={prepare}
   planReview={{passageLinks:new Map(),routes:new Map([['scene:z-gate',[{optionId:'option:cross',targetId:'scene:a-landing',label:'Cross the gate',sceneTitle:'The Landing'}]],
     ['scene:absent',[{optionId:'option:orphan',targetId:'scene:z-gate',label:'Orphan',sceneTitle:'The Gate'}]]]),onReviewScene:review}}/>);
 await screen.findByText(/Gate guardians · version 3 · Keeper/);expect(screen.getAllByRole('option').map(option=>(option as HTMLOptionElement).value)).toEqual(['scene:z-gate','scene:a-landing']);expect(screen.getByText(/links belong to scenes absent/)).toBeInTheDocument();
 fireEvent.click(screen.getByRole('button', {name:'Prepare encounter for The Landing'}));
 expect(prepare).toHaveBeenCalledExactlyOnceWith('scene:a-landing');
 expect(screen.getByText('1 connected path · 1 encounter selected')).toBeInTheDocument();
 expect(screen.getByText('Cross the gate → The Landing')).toBeInTheDocument();
 expect(screen.getByText('No connected paths')).toBeInTheDocument();
 expect(screen.getByText(/GM will need to look up source titles and page numbers manually/)).toBeInTheDocument();
 expect(screen.queryByText(/Orphan →/)).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Review The Gate in Plan'}));
 expect(review).toHaveBeenCalledExactlyOnceWith('scene:z-gate');
 expect(screen.queryByRole('button', {name:'Prepare encounter for The Gate'})).not.toBeInTheDocument();
 expect(screen.getByText(/Starting HP is unrecorded for Keeper/)).toBeInTheDocument();
 fireEvent.click(screen.getByRole('button', {name:'Edit prepared encounter for The Gate'}));
 expect(prepare).toHaveBeenLastCalledWith('scene:z-gate');
 fireEvent.click(screen.getByRole('checkbox'));expect(changed).toHaveBeenLastCalledWith({...request,encounters:[{scene_id:'scene:a-landing',template:null},{scene_id:'scene:z-gate',template:null}]});
 expect(screen.queryByText(/Starting HP is unrecorded for Keeper/)).not.toBeInTheDocument();
 expect(screen.getByText('1 connected path · 0 encounters selected')).toBeInTheDocument();
 fireEvent.change(screen.getByRole('combobox'),{target:{value:'scene:a-landing'}});expect(changed.mock.lastCall?.[0].entry_scene_id).toBe('scene:a-landing');
});

it('explains a linear handoff and offers preparation for the selected opening scene', async () => {
 const source = {playable_artifact_id:'doc-a',expected_playable_revision:2,
   expected_playable_work_revision_id:'rev-a',expected_playable_content_sha256:'a'.repeat(64)};
 const request = {...source,schema_version:'dmb_world_session_create_v1',entry_scene_id:'scene:gate',encounters:[]};
 api.preview.mockResolvedValue({request,scenes:[
   {scene_id:'scene:gate',name:'Gate',template:null},
   {scene_id:'scene:landing',name:'Landing',template:null},
 ],excluded_orphan_count:0});
 const onChange = vi.fn(), onPrepareChoice = vi.fn(), onFindSources = vi.fn();
 render(<WorldSessionPreparation worldId="elderwyld" source={source} onChange={onChange}
   planReview={{routes:new Map(),passageLinks:new Map(),onReviewScene:vi.fn(),onPrepareChoice,onFindSources}}/>);
 expect(await screen.findByText(/The GM can browse scenes in Plan order/)).toBeInTheDocument();
 expect(onChange).toHaveBeenLastCalledWith(request);
 fireEvent.change(screen.getByRole('combobox'),{target:{value:'scene:landing'}});
 fireEvent.click(screen.getByRole('button',{name:'Connect an opening choice'}));
 fireEvent.click(screen.getByRole('button',{name:'Find passages for the opening scene'}));
 expect(onPrepareChoice).toHaveBeenCalledExactlyOnceWith('scene:landing');
 expect(onFindSources).toHaveBeenCalledExactlyOnceWith('scene:landing');
 expect(onChange).toHaveBeenLastCalledWith({...request,entry_scene_id:'scene:landing'});
});
