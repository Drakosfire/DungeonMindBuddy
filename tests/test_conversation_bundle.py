import subprocess


def test_route(tmp_path):
    script = """
const {snapshot}=require('./evals/think_with_me/bundle_route.cjs');
const fs=require('node:fs'), assert=require('node:assert/strict');
const dir=process.argv[1];
fs.mkdirSync(dir+'/assets');
const key='assets/app-7.js';
fs.writeFileSync(dir+'/'+key,'original');
const pin={[key]:require('node:crypto').createHash('sha256').update('original').digest('hex')};
const get=snapshot(dir,pin);
const lookup=(url,method='GET')=>get({url:()=>'http://localhost/'+url,method:()=>method});
assert.equal(lookup(key).body.toString(),'original');
assert.equal(lookup(key).contentType,'text/javascript');
for(const name of ['api/live/agent/turn','health/ready','assets/unknown.js','adventure'])
  assert(!lookup(name));
assert(!lookup(key,'POST'));
fs.writeFileSync(dir+'/'+key,'changed');
assert.throws(()=>snapshot(dir,pin),/Changed/);
assert.equal(lookup(key).body.toString(),'original');
"""
    subprocess.run(["node", "-e", script, str(tmp_path)], check=True)
