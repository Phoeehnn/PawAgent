"""Exact executable business-value reward, shared by training and scoring."""
import json
from engine import execute

def encoded(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False)

def deliver(plan,receipt):
    if isinstance(plan,dict) and set(plan)=={'op','mode'} and plan['op']=='abstain' and plan['mode'] in ('clarify','return'):
        return {'result':{'action':plan['mode']},'rows':[]}
    return execute(plan,receipt)

def reward(text,receipt,target):
    try:
        result=deliver(json.loads(text),receipt)
        return float(encoded(result['result'])==encoded(target))
    except (TypeError,KeyError,ValueError):
        return 0.0
