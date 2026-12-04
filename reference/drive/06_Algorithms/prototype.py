"""Research-only integer AST evaluator, no eval or arbitrary code. Python 3.10+; jsonschema."""
import json, hashlib
from pathlib import Path
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parent

def load(name): return json.loads((ROOT/name).read_text(encoding='utf8'))
def checked(n):
    if type(n) is not int or abs(n)>10**15: raise ValueError('integer outside safe bounds')
    return n

def evaluate(node, inputs, depth=0, budget=None):
    if budget is None: budget=[256]
    budget[0]-=1
    if depth>32 or budget[0]<0: raise ValueError('expression limit exceeded')
    if 'ref' in node: return checked(inputs[node['ref']])
    if 'const' in node: return checked(node['const'])
    a,b=(evaluate(n,inputs,depth+1,budget) for n in node['args'])
    op=node['op']
    if op=='add': v=a+b
    elif op=='sub': v=a-b
    elif op=='mul': v=a*b
    elif op=='mod' and b>0: v=a%b
    elif op=='floor_div' and b>0: v=a//b
    else: raise ValueError('unsupported operator or invalid divisor')
    return checked(v)

def run(rule, inputs):
    if set(inputs)!=set(rule['inputs']): raise ValueError('input keys mismatch')
    for k,s in rule['inputs'].items():
        if not s['min']<=checked(inputs[k])<=s['max']: raise ValueError('input out of range')
    return evaluate(rule['expression'],inputs)

def main():
    resources=load('resources.json'); pack=load('vedic_rao_2000.draft.json')
    Draft202012Validator(load('resource.schema.json')).validate(resources)
    Draft202012Validator(load('rule_pack.schema.json')).validate(pack)
    sources={r['source_id']:r for r in resources['sources']}; rules={r['rule_id']:r for r in pack['rules']}
    assert len(rules)==len(pack['rules'])
    for r in rules.values():
        source=sources[r['source']['source_id']]; assert source['sha256']==r['source']['sha256']; assert max(r['source']['pdf_pages'])<=source['pdf_pages']
    cases=load('test_cases.json'); passed=0
    for case in cases:
        actual=run(rules[case['rule_id']],case['inputs']); assert actual==case['expected'], (case,actual); passed+=1
    # invalid input handling
    for bad in [-1,1296000,1.5,True]:
        try: run(rules['RASI-001'],{'longitude':bad})
        except ValueError: passed+=1
        else: raise AssertionError('accepted invalid input')
    # change resource expression, not engine, using a hypothetical 28 equal sectors (not a real 28-star profile)
    import copy
    variant=copy.deepcopy(rules['NAKHAT-001']); variant['expression']={'op':'add','args':[{'op':'floor_div','args':[{'op':'mul','args':[{'ref':'longitude'},{'const':28}]},{'const':1296000}]},{'const':1}]}
    assert run(rules['NAKHAT-001'],{'longitude':47000})==1 and run(variant,{'longitude':47000})==2
    passed+=1
    print(f'{passed}/{len(cases)+5} tests PASS; 2 schemas validated; pack draft only; SHA256 {hashlib.sha256((ROOT/"vedic_rao_2000.draft.json").read_bytes()).hexdigest()}')
if __name__=='__main__':main()
