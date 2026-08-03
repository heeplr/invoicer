import logging
import json

def apply_fun_at_path(d, path, fun):
    """apply function to element at path"""
    # recurse into every item if we're currently inside a list
    if isinstance(d, list):
        for item in d:
            apply_fun_at_path(item, path, fun)
        return True

    # not a dict, or this key doesn't exist here - nothing to do
    if not isinstance(d, dict) or path[0] not in d:
        return False

    key, rest = path[0], path[1:]
    # reached the target key
    if not rest:
        if isinstance(d[key], list):
            d[key] = fun(d[key])
        return True
    # descend further
    apply_fun_at_path(d[key], rest, fun)


def dict_to_obj(d, obj, path=[]):
    for key, value in d.items():
        # got a nested dict?
        if isinstance(value, dict):
            target_obj = getattr(obj, key)
            current_path = path + [ key ]
            # some recursive fun
            # @todo improve this - until then better NOT pass untrusted input
            dict_to_obj(value, target_obj, current_path)

        # got a list?
        elif isinstance(value, list):
            # get object for this key
            target_obj = getattr(obj, key)
            log.debug(f"{".".join(path)}.{key} += {value}")
            for item in value:
                target_obj.add(item)
        else:
            log.debug(f"{".".join(path)}.{key} = {value}")
            # set value
            setattr(obj, key, value)

def params_to_dict(parameters):
    """parse multiple json string encoded dicts
       and merge into single python dict"""
    r = {}
    for p in parameters:
        pdict = json.loads(p)
        r = mergedict(r, pdict)
    return r

def mergedict(a: dict, b: dict, path=[]):
    """merge two dictionaries recursively"""
    for key in b:
        if key in a:
            # values are dicts?
            if isinstance(a[key], dict) and isinstance(b[key], dict):
                mergedict(a[key], b[key], path + [str(key)])

            # values are lists?
            elif isinstance(a[key], list) and isinstance(b[key], list):
                for item_a, item_b in zip(a[key], b[key]):
                    mergedict(item_a, item_b, path + [str(key)])

            # don't overwrite existing value if it's not a dict
            elif a[key] != b[key]:
                raise ValueError(f'Conflict at {'.'.join(path + [str(key)])} (a: {type(a[key])} b: {type(b[key])})')
        else:
            # copy value if it's not existing already
            a[key] = b[key]
    return a


# ---------------------------------------------------------------------
log = logging.getLogger(__name__)
