import {render,screen,fireEvent,cleanup} from '@testing-library/react';
import {afterEach,expect,it,vi} from 'vitest';
import {WorldSessionPreparation} from './WorldSessionPreparation';
const api=vi.hoisted(()=>({preview:vi.fn()}));vi.mock('./runEncountersApi',()=>({previewSession:api.preview}));afterEach(()=>{cleanup();vi.resetAllMocks();});
it('shows names and versions and requires explicit scene/encounter choices',async()=>{
 const source={playable_artifact_id:'doc-a',expected_playable_revision:2,expected_playable_work_revision_id:'rev-a',expected_playable_content_sha256:'a'.repeat(64)};
 const template={encounter_id:'template-a',revision:3,digest:'sha256:a'};
 const request={...source,schema_version:'dmb_world_session_create_v1',entry_scene_id:'scene:z-gate',encounters:[{scene_id:'scene:a-landing',template:null},{scene_id:'scene:z-gate',template}]};
 api.preview.mockResolvedValue({request,scenes:[{scene_id:'scene:z-gate',name:'The Gate',encounter_name:'Gate guardians',enemies:['Keeper'],template},{scene_id:'scene:a-landing',name:'The Landing',encounter_name:null,enemies:[],template:null}],excluded_orphan_count:1});
 const changed=vi.fn(), prepare=vi.fn();render(<WorldSessionPreparation worldId="elderwyld" source={source} entrySceneId="scene:z-gate" onChange={changed} onPrepareScene={prepare}/>);
 await screen.findByText(/Gate guardians · version 3 · Keeper/);expect(screen.getAllByRole('option').map(option=>(option as HTMLOptionElement).value)).toEqual(['scene:z-gate','scene:a-landing']);expect(screen.getByText(/links belong to scenes absent/)).toBeInTheDocument();
 fireEvent.click(screen.getByRole('button', {name:'Prepare encounter for The Landing'}));
 expect(prepare).toHaveBeenCalledExactlyOnceWith('scene:a-landing');
 expect(screen.queryByRole('button', {name:'Prepare encounter for The Gate'})).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('checkbox'));expect(changed).toHaveBeenLastCalledWith({...request,encounters:[{scene_id:'scene:a-landing',template:null},{scene_id:'scene:z-gate',template:null}]});
 fireEvent.change(screen.getByRole('combobox'),{target:{value:'scene:a-landing'}});expect(changed.mock.lastCall?.[0].entry_scene_id).toBe('scene:a-landing');
});
