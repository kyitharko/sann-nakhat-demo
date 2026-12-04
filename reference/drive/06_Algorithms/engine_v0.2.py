"""Draft, deterministic integer rules; no arbitrary code execution."""
import json, hashlib, copy
from pathlib import Path
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parent
PACK='vedic_rao_2000_v0.2.draft.json'
def load(name): return json.loads((ROOT/name).read_text(encoding='utf8'))
def checked(n):
    if type(n) is not int or abs(n)>10**15: raise ValueError('integer outside safe bounds')
    return n

def evaluate(node, inputs, tables, depth=0, budget=None):
    if budget is None: budget=[256]
    budget[0]-=1
    if depth>32 or budget[0]<0: raise ValueError('expression limit exceeded')
    if 'ref' in node:
        if node['ref'] not in inputs: raise ValueError('unknown input')
        return checked(inputs[node['ref']])
    if 'const' in node: return checked(node['const'])
    if 'lookup' in node:
        if node['lookup'] not in tables: raise ValueError('unknown table')
        idx=evaluate(node['index'],inputs,tables,depth+1,budget); table=tables[node['lookup']]
        if not 0<=idx<len(table): raise ValueError('lookup out of bounds')
        return checked(table[idx])
    a,b=(evaluate(n,inputs,tables,depth+1,budget) for n in node['args'])
    op=node['op']
    if op=='add': v=a+b
    elif op=='sub': v=a-b
    elif op=='mul': v=a*b
    elif op=='mod' and b>0: v=a%b
    elif op=='floor_div' and b>0: v=a//b
    else: raise ValueError('unsupported operator or invalid divisor')
    return checked(v)

class Engine:
    def __init__(self,pack=None):
        self.pack=copy.deepcopy(pack if pack is not None else load(PACK)); resources=load('resources.json')
        Draft202012Validator(load('resource.schema.json')).validate(resources)
        Draft202012Validator(load('rule_pack_v0.2.schema.json')).validate(self.pack)
        self.sources={r['source_id']:r for r in resources['sources']}
        self.rules={r['rule_id']:r for r in self.pack['rules']}; self.tables=self.pack['tables']
        if len(self.rules)!=len(self.pack['rules']): raise ValueError('duplicate rule ID')
        for r in self.rules.values():
            source=self.sources.get(r['source']['source_id']); pages=r['source']['pdf_pages']
            if not source or source['sha256']!=r['source']['sha256'] or not pages or max(pages)>source['pdf_pages']: raise ValueError('invalid source')
            if any(spec['min']>spec['max'] for spec in r['inputs'].values()): raise ValueError('invalid input range')
            if any(not set(c['lt'])<=set(r['inputs']) for c in r.get('constraints',[])): raise ValueError('unknown constraint input')
            self._check_refs(r['expression'],r['inputs'])
        self.digest=hashlib.sha256(json.dumps(self.pack,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    def _check_refs(self,node,inputs,depth=0):
        if depth>32: raise ValueError('expression depth')
        if 'ref' in node and node['ref'] not in inputs: raise ValueError('unknown input')
        if 'lookup' in node:
            if node['lookup'] not in self.tables: raise ValueError('unknown table')
            self._check_refs(node['index'],inputs,depth+1)
        for arg in node.get('args',[]): self._check_refs(arg,inputs,depth+1)
    def run(self,id,inputs):
        rule=self.rules[id]
        if set(inputs)!=set(rule['inputs']): raise ValueError('input keys mismatch')
        for k,s in rule['inputs'].items():
            if not s['min']<=checked(inputs[k])<=s['max']: raise ValueError('input out of range')
        for c in rule.get('constraints',[]):
            a,b=c['lt']
            if not inputs[a]<inputs[b]: raise ValueError('constraint failed')
        return evaluate(rule['expression'],inputs,self.tables)
    def result(self,id,inputs):
        return {'rule_id':id,'rule_version':self.rules[id]['version'],'pack_version':self.pack['version'],'pack_digest':self.digest,'inputs':inputs,'value':self.run(id,inputs),'unit':self.rules[id]['output']['unit'],'source':self.rules[id]['source']}

def main():
    from jsonschema.exceptions import ValidationError
    e=Engine(); cases=load('chapter1_test_cases_v0.2.json'); counts={}
    for c in cases:
        actual=e.run(c['rule_id'],c['inputs'])
        if actual!=c['expected']: raise AssertionError((c,actual))
        counts[c['rule_id']]=counts.get(c['rule_id'],0)+1
    invalid=[('RASI-001',{'longitude':x}) for x in [-1,1296000,1.5,True]]+ [('HORA-001',{'elapsed':86400,'day_duration':86400}),('HORA-001',{'elapsed':1,'day_duration':0}),('KARANA-002',{'slot':61}),('HORA-002',{'weekday':0,'hora':1}),('BHAVA-001',{'planet_rasi':1,'reference_rasi':13}),('RASI-001',{}),('RASI-001',{'longitude':0,'extra':1})]
    for id,inputs in invalid:
        try: e.run(id,inputs)
        except ValueError: pass
        else: raise AssertionError(('accepted invalid',id,inputs))
    mutations=0
    for field in ['expression','table']:
        p=copy.deepcopy(e.pack); p['version']='0.2.1'
        if field=='expression':
            rule=next(r for r in p['rules'] if r['rule_id']=='NAKHAT-001'); rule['expression']={'const':2}; rule['version']='0.2.1'; id='NAKHAT-001'; inputs={'longitude':0}; expected=2
        else:
            p['tables']['karana_cycle'][0]=1; id='KARANA-002'; inputs={'slot':1}; expected=1
        changed=Engine(p)
        assert changed.run(id,inputs)==expected and e.run(id,inputs)!=expected and changed.digest!=e.digest
        mutations+=1
    reject=0
    for mode in ['duplicate','source','ref','table','operator']:
        p=copy.deepcopy(e.pack)
        if mode=='duplicate': p['rules'].append(p['rules'][0])
        elif mode=='source': p['rules'][0]['source']['sha256']='0'*64
        elif mode=='ref': p['rules'][0]['expression']={'ref':'missing'}
        elif mode=='table': p['rules'][0]['expression']={'lookup':'missing','index':{'const':0}}
        else:p['rules'][0]['expression']={'op':'eval','args':[{'const':1},{'const':2}]}
        try: Engine(p)
        except (ValueError,ValidationError): reject+=1
        else: raise AssertionError(('accepted bad pack',mode))
    labels=load('terminology_v0.2.json')['groups']; label_checks=0
    for group,expected in [('graha',9),('rasi',12),('nakshatra',27),('karana',11),('yoga',27),('tithi',30),('paksha',2),('weekday',7),('terms',22)]:
        assert [x['id'] for x in labels[group]['entries']]==list(range(1,expected+1)); label_checks+=1
    total=len(cases)+len(invalid)+mutations+reject+label_checks
    print(f'{total}/{total} PASS | {len(e.rules)} rules | {len(cases)} calculation fixtures | {len(invalid)} invalid inputs | {mutations} resource changes | {reject} malformed packs | {label_checks} terminology ID checks')
    for k,v in counts.items(): print(f'{k}: {v} PASS')
    print('Pack canonical SHA256:',e.digest)
    print('Draft research only; no astronomical provider or expert validation.')
if __name__=='__main__':main()
