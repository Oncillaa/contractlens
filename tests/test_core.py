import copy
import unittest

from contractlens import compare, InputError


def doc(op=None, version="3.1.0"):
    return {"openapi": version, "paths": {"/items": {"post": op or {"responses": {"200": {"description": "ok"}}}}}}


def body(s, incoming):
    media = {"content": {"application/json": {"schema": s}}}
    if incoming:
        return doc({"requestBody": media, "responses": {"201": {"description": "saved"}}})
    return doc({"responses": {"200": {"description": "ok", **media}}})


def levels(a, b, incoming=True):
    return [f["level"] for f in compare(body(a, incoming), body(b, incoming))["findings"]]


class Rules(unittest.TestCase):
    def test_identity(self):
        self.assertFalse(compare(doc(), doc())["findings"])

    def test_route_removed(self):
        other = doc()
        other["paths"] = {}
        f, = compare(doc(), other)["findings"]
        self.assertEqual((f["rule"], f["level"], f["location"]), ("operation.removed", "breaking", "/paths/~1items/post"))
        self.assertEqual(compare(other, doc())["summary"]["info"], 1)

    def test_type_number_integer(self):
        n, i = {"type": "number"}, {"type": "integer"}
        self.assertEqual(levels(n, i), ["breaking"])
        self.assertEqual(levels(n, i, False), ["info"])
        self.assertEqual(levels(i, n, False), ["breaking"])

    def test_enum(self):
        a,b = {"enum": ["a","b"]}, {"enum":["b"]}
        self.assertEqual(levels(a,b), ["breaking"])
        self.assertEqual(levels(a,b,False), ["info"])
        self.assertEqual(levels({},a), ["breaking"])
        self.assertEqual(levels(a,{},False), ["breaking"])
        self.assertEqual(levels(a,{"enum":["b","a"]}), [])

    def test_json_enum_equality(self):
        self.assertEqual(levels({"enum":[1,{"n":[2.0]}]}, {"enum":[1.0,{"n":[2]}]}), [])
        self.assertEqual(levels({"enum":[True]}, {"enum":[1]}), ["breaking"])

    def test_opaque_keywords_json_boolean_equality(self):
        self.assertEqual(levels({"const":True},{"const":1}), ["review"])
        self.assertEqual(levels({"allOf":[{"properties":{"x":{"const":True}}}]}, {"allOf":[{"properties":{"x":{"const":1}}}]}), ["review"])
        self.assertEqual(levels({"const":1},{"const":1.0}), [])

    def test_exclusive_bounds_cross_dialects(self):
        self.assertEqual(levels({"minimum":3},{"exclusiveMinimum":3}), ["breaking"])
        self.assertEqual(levels({"minimum":3},{"minimum":3,"exclusiveMinimum":2}), [])
        x, y = body({"maximum":6},True), body({"maximum":6,"exclusiveMaximum":True},True)
        x["openapi"] = y["openapi"] = "3.0.4"
        self.assertEqual(compare(x,y)["summary"]["breaking"],1)
        with self.assertRaises(InputError):
            levels({"exclusiveMinimum":True},{"minimum":1})

    def test_type_null(self):
        a,b = {"type":["string","null"]},{"type":"string"}
        self.assertEqual(levels(a,b), ["breaking"])
        x,y = body({"type":"string","nullable": True},True), body(b,True)
        x["openapi"] = y["openapi"] = "3.0.4"
        self.assertEqual(compare(x,y)["summary"]["breaking"],1)

    def test_directional_bounds(self):
        for k,old,new in [("maximum",8,5),("minimum",0,1),("maxItems",3,2),("minLength",2,3)]:
            with self.subTest(k=k):
                self.assertEqual(levels({k:old},{k:new}), ["breaking"])
                self.assertEqual(levels({k:old},{k:new},False), ["info"])
                self.assertEqual(levels({k:new},{},False), ["breaking"])

    def test_required(self):
        a = {"properties":{"name":{"type":"string"}}}
        b = {**a, "required":["name"]}
        self.assertEqual(levels(a,b), ["breaking"])
        self.assertEqual(levels(b,a,False), ["breaking"])

    def test_readonly_and_writeonly(self):
        for read,incoming in [('readOnly',True),('writeOnly',False)]:
            a = {"properties":{"id":{"type":"string",read:True}}}
            b = {**a, "required":["id"]}
            self.assertEqual(levels(a,b,incoming), [])
            self.assertEqual(levels(a,b,not incoming), ["breaking" if not incoming else "info"])

    def test_field_remove_review_and_array_recursion(self):
        a={"type":"array","items":{"properties":{"a":{}}}}
        b={"type":"array","items":{"properties":{}}}
        f, = compare(body(a,True),body(b,True))['findings']
        self.assertEqual(f['rule'],'field.removed')
        self.assertTrue(f['location'].endswith('/items/properties/a'))

    def test_additional_properties(self):
        self.assertEqual(levels({},{"additionalProperties":False}),["breaking"])
        self.assertEqual(levels({"additionalProperties":False},{},False),["breaking"])

    def test_schemas_via_local_ref_and_escape(self):
        a=body({"$ref":"#/components/schemas/a~1b~0c"},True)
        a['components']={'schemas':{'a/b~c':{'maxLength':8}}}
        b=copy.deepcopy(a)
        b['components']['schemas']['a/b~c']['maxLength']=7
        self.assertEqual(compare(a,b)['summary']['breaking'],1)

    def test_recursive_ref_still_reports_other_property(self):
        a=body({"$ref":"#/components/schemas/Node"},True)
        a['components']={'schemas':{'Node':{'properties':{'next':{'$ref':'#/components/schemas/Node'}, 'n':{'maximum':8}}}}}
        b=copy.deepcopy(a)
        b['components']['schemas']['Node']['properties']['n']['maximum']=7
        self.assertEqual(compare(a,b)['summary']['breaking'],1)

    def test_refs_unresolved_and_opaque(self):
        for ref in ('file:///not-fetched', 'https://example.invalid/no-fetch', '#/missing'):
            self.assertEqual(levels({'$ref':ref},{'$ref':ref}),['review'])
        self.assertEqual(levels({'oneOf':[{'$ref':'#/components/schemas/X'}]},
                                {'oneOf':[{'$ref':'#/components/schemas/X'}]}),['review'])
        self.assertEqual(levels({'pattern':'a'},{'pattern':'b'}),['review'])

    def test_path_parameter_merging_and_header_normalization(self):
        a = doc()
        a['paths']['/items']['parameters']=[{'name':'X-PAGE','in':'header','required':True}]
        b=copy.deepcopy(a)
        b['paths']['/items']['post']['parameters']=[{'name':'x-page','in':'header','required':False}]
        f,=compare(a,b)['findings']
        self.assertEqual((f['rule'], f['level']),('parameter.required','info'))

    def test_body_and_media(self):
        a=body({'type':'string'},True)
        b=copy.deepcopy(a)
        b['paths']['/items']['post']['requestBody']={'required':True,'content':{'text/plain':{}}}
        self.assertEqual(compare(a,b)['summary'],{'breaking':2,'review':0,'info':1})

    def test_status_and_security(self):
        a,b=doc(),doc()
        b['paths']['/items']['post']['responses']['401']={'description':'unauthorized'}
        b['security']=[{'key':[]}]
        self.assertEqual({f['rule'] for f in compare(a,b)['findings']},{'response.status','operation.security'})

    def test_unsupported_version_and_invalid_input(self):
        for d in [None,{}, {'openapi':'3.2.0','paths':{}},{'openapi':'3.1.0','paths':[]}]:
            with self.assertRaises(InputError):
                compare(doc(),d)
        with self.assertRaises(InputError):
            levels({'required':[3]}, {})

    def test_description_and_case_of_route(self):
        self.assertEqual(levels({'description':'a'},{'description':'b'}),[])
        a,b=doc(),doc()
        b['paths']['/ITEMS'] = b['paths'].pop('/items')
        self.assertEqual(compare(a,b)['summary'],{'breaking':1,'review':0,'info':1})


if __name__ == "__main__":
    unittest.main()
