"""Read-only, integer column arithmetic for a table already supplied by the user."""
SCHEMA = {
    "name": "table_subtract",
    "description": "在用户给出的表上按原行序计算一列减去若干列及可选常数。提供真实列名，可另选一列作为行标识。返回每行的算式和数值。",
    "input_schema": {
        "type":"object","additionalProperties":False,
        "properties":{
            "start_column":{"type":"string"},
            "subtract_columns":{"type":"array","items":{"type":"string"}},
            "constant":{"type":"integer","description":"各行额外减去的同一个整数，缺省为零。"},
            "label_column":{"type":"string"}},
        "required":["start_column","subtract_columns"]}}


def table_subtract(rows, args):
    start=args.get("start_column"); minus=args.get("subtract_columns")
    constant=args.get("constant",0);label=args.get("label_column")
    if (not isinstance(start,str) or not start or not isinstance(minus,list) or
        not all(isinstance(k,str) and k for k in minus) or type(constant) is not int or
        (label is not None and not isinstance(label,str))):
        raise ValueError("请提供列名、被减列列表及可选的整数常数")
    if len(set([start,*minus]))!=1+len(minus):
        raise ValueError("列名重复，请核对算式")
    result=[]
    for index,row in enumerate(rows,1):
        if any(k not in row or type(row[k]) is not int for k in (start,*minus)):
            raise ValueError("指定列缺失或不是整数")
        if label is not None and label not in row:
            raise ValueError("行标识列不存在")
        values=[row[k] for k in minus]
        item=dict(row=index,start=row[start],subtract=values,constant=constant,value=row[start]-sum(values)-constant)
        if label is not None:
            item["label"]=row[label]
        result.append(item)
    return result
