"""Rules are from the perspective of a client built against the old contract."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import re
from urllib.parse import unquote

METHODS = frozenset("get put post delete options head patch trace".split())
META = frozenset("description title example examples deprecated externalDocs $comment".split())
LIMITS = {"minLength": 1, "minItems": 1, "minProperties": 1, "minimum": 1,
          "maxLength": -1, "maxItems": -1, "maxProperties": -1, "maximum": -1}
KNOWN = {"exclusiveMinimum", "exclusiveMaximum", "type", "enum", "nullable", "properties", "required", "items", "additionalProperties", "readOnly", "writeOnly"}
ORDER = {"breaking": 0, "review": 1, "info": 2}


class InputError(ValueError):
    """Invalid or unsupported input document."""


def obj(value, location):
    if not isinstance(value, dict):
        raise InputError(f"{location}: expected an object")
    return value


def arr(value, location):
    if not isinstance(value, list):
        raise InputError(f"{location}: expected an array")
    return value


def ptr(base, *parts):
    return base + "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in parts)


def token(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def enum_key(value):
    """JSON Schema values: 1 and 1.0 are equal, but true and 1 are distinct."""
    if type(value) in (float, int):
        return ("number", value)
    if isinstance(value, dict):
        return ("object", tuple(sorted((k, enum_key(v)) for k, v in value.items())))
    if isinstance(value, list):
        return ("array", tuple(map(enum_key, value)))
    return (type(value).__name__, value)


def brief(value):
    s = token(value)
    return s if len(s) <= 100 else s[:97] + "..."


@dataclass(frozen=True)
class Finding:
    level: str
    rule: str
    operation: str
    location: str
    message: str


class Unresolved(Exception):
    pass


def resolve(value, doc):
    refs = set()
    while isinstance(value, dict) and "$ref" in value:
        ref = value["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/"):
            raise Unresolved("Only in-document JSON Pointer references are resolved.")
        if set(value) - ({"$ref"} | META):
            raise Unresolved("Reference has structural siblings; compare the combined schema manually.")
        if ref in refs or len(refs) >= 64:
            raise Unresolved("Repeated or deeply chained reference.")
        refs.add(ref)
        dest = doc
        try:
            for part in unquote(ref[2:]).split("/"):
                key = part.replace("~1", "/").replace("~0", "~")
                if isinstance(dest, list) and re.fullmatch(r"0|[1-9][0-9]*", key):
                    dest = dest[int(key)]
                else:
                    dest = dest[key]
        except (KeyError, IndexError, TypeError, ValueError):
            raise Unresolved("Local reference target is missing or invalid.") from None
        value = dest
    return value


def validate_root(doc):
    doc = obj(doc, "root")
    if not isinstance(doc.get("openapi"), str) or not re.fullmatch(r"3\.[01]\.\d+", doc["openapi"]):
        raise InputError("expected an OpenAPI 3.0.x or 3.1.x JSON document")
    paths = obj(doc.get("paths"), "/paths")
    if any(not (p.startswith("/") or p.startswith("x-")) for p in paths):
        raise InputError("/paths: expected a route beginning with /")


class Inspector:
    def __init__(self, old, new):
        self.docs = old, new
        self.out = set()
        self.op = "(document)"
        self.work = 0

    def add(self, level, rule, loc, msg):
        self.out.add(Finding(level, rule, self.op, loc, msg))

    def resolve(self, value, side, loc):
        try:
            return resolve(value, self.docs[side])
        except Unresolved as exc:
            self.add("review", "ref.unresolved", loc, str(exc))
            return None

    def schema(self, a, b, loc, incoming, seen=frozenset()):
        self.work += 1
        if self.work > 100_000:
            raise InputError("comparison exceeds the schema visit budget (100000)")
        a, b = self.resolve(a, 0, loc), self.resolve(b, 1, loc)
        if a is None or b is None:
            return
        if type(a) is bool or type(b) is bool:
            if a != b:
                self.add("review", "schema.boolean", loc, "Boolean schema changed.")
            return
        a, b = obj(a, loc), obj(b, loc)
        pair = (id(a), id(b))
        if pair in seen:
            return
        if len(seen) >= 96:
            raise InputError("schema nesting exceeds the comparison limit (96)")
        seen = seen | {pair}
        # input: reject previously valid values; output: admit previously invalid values.
        def direction(rule, key, shrinks, msg):
            self.add("breaking" if shrinks == incoming else "info", rule, ptr(loc, key), msg)
        unknown = (set(a) | set(b)) - KNOWN - META - set(LIMITS)
        for k in sorted(unknown):
            if k.startswith("x-"):
                continue
            # Refs inside an opaque keyword can point to components changed elsewhere.
            has_ref = lambda v: '"$ref":' in token(v)
            if (k in a) != (k in b) or enum_key(a.get(k)) != enum_key(b.get(k)) or has_ref(a.get(k)) or has_ref(b.get(k)):
                self.add("review", "schema.keyword", ptr(loc, k), f"Check {k}: this keyword is not interpreted.")
        def types(schema, side):
            t = schema.get("type")
            allowed = {"array", "boolean", "integer", "number", "null", "object", "string"}
            if t is None:
                return allowed
            members = t if isinstance(t, list) else [t]
            if not all(isinstance(m, str) and m in allowed for m in members):
                raise InputError(f"{loc}: invalid type")
            domain = set(members)
            if "number" in domain:
                domain.add("integer")
            if self.docs[side]["openapi"].startswith("3.0.") and schema.get("nullable") is True:
                domain.add("null")
            return domain
        ta, tb = types(a, 0), types(b, 1)
        if ta != tb:
            bad = bool(ta - tb if incoming else tb - ta)
            self.add("breaking" if bad else "info", "schema.type", ptr(loc, "type"),
                     f"Type changed: {brief(a.get('type'))} → {brief(b.get('type'))} (including nullability).")
        if "enum" in a or "enum" in b:
            def enum(s):
                if "enum" not in s:
                    return None
                return {enum_key(x) for x in arr(s["enum"], loc)}
            x, y = enum(a), enum(b)
            if x != y:
                origin, accepted = (x, y) if incoming else (y, x)
                bad = accepted is not None and (origin is None or bool(origin - accepted))
                self.add("breaking" if bad else "info", "schema.enum", ptr(loc, "enum"),
                         f"Allowed values changed: {brief(a.get('enum'))} → {brief(b.get('enum'))}.")
        for key, sign in LIMITS.items():
            if key in ("minimum", "maximum"):
                exclusive = "exclusive" + key.title()
                def bound(s, side):
                    val = s.get(key)
                    ex = s.get(exclusive)
                    if val is not None and type(val) not in (int, float):
                        raise InputError(f"{loc}: {key} must be numeric")
                    if self.docs[side]["openapi"].startswith("3.0."):
                        if ex is not None and type(ex) is not bool:
                            raise InputError(f"{loc}: {exclusive} must be a boolean in 3.0")
                        return (sign * val, bool(ex)) if val is not None else (float("-inf"), False)
                    if ex is not None and type(ex) not in (int, float):
                        raise InputError(f"{loc}: {exclusive} must be numeric in 3.1")
                    choices = [(float("-inf"), False)]
                    if val is not None:
                        choices.append((sign*val, False))
                    if ex is not None:
                        choices.append((sign*ex, True))
                    return max(choices)
                left, right = bound(a, 0), bound(b, 1)
                if left != right:
                    def label(pair):
                        if pair[0] == float("-inf"):
                            return "unbounded"
                        return str(sign * pair[0]) + (" (exclusive)" if pair[1] else "")
                    direction("schema.bound", exclusive if (left[1] or right[1]) else key, right > left,
                              f"{key}: {label(left)} → {label(right)}.")
                continue
            x, y = a.get(key), b.get(key)
            if x == y:
                continue
            if any(type(v) not in (int, float) for v in (x, y) if v is not None):
                raise InputError(f"{loc}: {key} must be numeric")
            shrinks = x is None or (y is not None and sign * y > sign * x)
            direction("schema.bound", key, shrinks, f"{key}: {x} → {y}.")
        ra, rb = (arr(v.get("required", []), loc) for v in (a, b))
        if any(not isinstance(n, str) for n in ra + rb):
            raise InputError(f"{loc}: required must contain strings")
        pa, pb = (obj(v.get("properties", {}), loc) for v in (a, b))
        # OpenAPI readOnly/writeOnly affect which side a required property applies to.
        def visible(props, name, side):
            v = self.resolve(props.get(name, {}), side, ptr(loc, "properties", name))
            return not isinstance(v, dict) or not v.get("readOnly" if incoming else "writeOnly", False)
        ra = {name for name in ra if visible(pa, name, 0)}
        rb = {name for name in rb if visible(pb, name, 1)}
        for name in sorted(ra ^ rb):
            direction("field.required", "required", name in rb,
                      f"{name!r} is now {'required' if name in rb else 'optional'}.")
        for name in sorted(set(pa) | set(pb)):
            at = ptr(loc, "properties", name)
            va, vb = (name in pa and visible(pa, name, 0)), (name in pb and visible(pb, name, 1))
            if not va and not vb:
                continue
            if va != vb and name in pa and name in pb:
                self.add("review", "field.visibility", at, "Directional property visibility changed.")
            elif name in pa and name in pb:
                self.schema(pa[name], pb[name], at, incoming, seen)
            else:
                adding = name in pb
                self.add("review", "field.added" if adding else "field.removed", at,
                         f"Property {'introduced' if adding else 'no longer declared'}; check open-object and client behavior.")
        xp, yp = a.get("additionalProperties", True), b.get("additionalProperties", True)
        if isinstance(xp, dict) and isinstance(yp, dict):
            self.schema(xp, yp, ptr(loc, "additionalProperties"), incoming, seen)
        elif xp != yp:
            if type(xp) is bool and type(yp) is bool:
                direction("schema.additional", "additionalProperties", not yp,
                          f"Unlisted properties {'allowed' if yp else 'forbidden'}.")
            else:
                self.add("review", "schema.additional", ptr(loc, "additionalProperties"),
                         "Rules for unlisted properties changed.")
        if "items" in a or "items" in b:
            self.schema(a.get("items", {}), b.get("items", {}), ptr(loc, "items"), incoming, seen)

    def content(self, a, b, loc, incoming):
        a, b = obj(a, loc), obj(b, loc)
        for media in sorted(set(a) | set(b)):
            at = ptr(loc, media)
            if media not in a or media not in b:
                adding = media in b
                level = ("info" if adding else "breaking") if incoming else "review"
                if incoming and any("*" in k for k in set(a) | set(b)):
                    level = "review"
                self.add(level, "media.added" if adding else "media.removed", at,
                         f"{'Request' if incoming else 'Response'} media type {media!r} {'added' if adding else 'removed'}.")
            else:
                x, y = obj(a[media], at), obj(b[media], at)
                self.schema(x.get("schema", {}), y.get("schema", {}), ptr(at, "schema"), incoming)
                if x.get("encoding") != y.get("encoding"):
                    self.add("review", "media.encoding", at, "Media encoding changed.")

    def params(self, path, op, side, loc):
        result = {}
        complete = True
        for scope in (path, op):
            unique = set()
            for item in arr(scope.get("parameters", []), loc):
                p = self.resolve(item, side, loc)
                if p is None:
                    complete = False
                    continue
                p = obj(p, loc)
                name, place = p.get("name"), p.get("in")
                if not isinstance(name, str) or not name or place not in ("path", "query", "cookie", "header"):
                    raise InputError(f"{loc}: invalid parameter name/location")
                key = place, name.lower() if place == "header" else name
                if key in unique:
                    raise InputError(f"{loc}: duplicate parameter {key}")
                unique.add(key)
                result[key] = p
        return result, complete

    def operation(self, a, b, old_path, new_path, loc):
        for k in ("security", "servers"):
            x, y = (v.get(k, p.get(k, d.get(k))) for v, p, d in zip((a, b), (old_path, new_path), self.docs))
            if x != y:
                self.add("review", "operation." + k, ptr(loc, k), f"Effective {k} changed.")
        if a.get("operationId") != b.get("operationId"):
            self.add("review", "operation.id", ptr(loc, "operationId"), "Generated client method names may change.")
        if a.get("callbacks") != b.get("callbacks"):
            self.add("review", "operation.callbacks", ptr(loc, "callbacks"), "Callbacks changed; inspect separately.")
        pa, oka = self.params(old_path, a, 0, ptr(loc, "parameters"))
        pb, okb = self.params(new_path, b, 1, ptr(loc, "parameters"))
        for key in sorted(set(pa) | set(pb)):
            at = ptr(loc, "parameters", *key)  # semantic identifier, not array offset
            p, q = pa.get(key), pb.get(key)
            required = lambda v: key[0] == "path" or v.get("required", False)
            if p is None:
                if oka:
                    self.add("breaking" if required(q) else "info", "parameter.added", at,
                             f"New {'required' if required(q) else 'optional'} {key[0]} parameter.")
            elif q is None:
                if okb:
                    self.add("review", "parameter.removed", at, "Parameter no longer declared.")
            else:
                if required(q) != required(p):
                    self.add("breaking" if required(q) else "info", "parameter.required", at,
                             f"Parameter is now {'required' if required(q) else 'optional'}.")
                self.schema(p.get("schema", {}), q.get("schema", {}), ptr(at, "schema"), True)
                self.content(p.get("content", {}), q.get("content", {}), ptr(at, "content"), True)
                for k in ("style", "explode", "allowReserved", "allowEmptyValue"):
                    if p.get(k) != q.get(k):
                        self.add("review", "parameter.encoding", ptr(at, k), f"Parameter {k} changed.")
        at = ptr(loc, "requestBody")
        x, y = self.resolve(a.get("requestBody", {}), 0, at), self.resolve(b.get("requestBody", {}), 1, at)
        if x is not None and y is not None:
            x, y = obj(x, at), obj(y, at)
            if x.get("required", False) != y.get("required", False):
                self.add("breaking" if y.get("required") else "info", "body.required", at,
                         f"Request body is now {'required' if y.get('required') else 'optional'}.")
            self.content(x.get("content", {}), y.get("content", {}), ptr(at, "content"), True)
        ra, rb = (obj(v.get("responses", {}), ptr(loc, "responses")) for v in (a, b))
        for status in sorted(set(ra) | set(rb)):
            if status.startswith("x-"):
                continue
            at = ptr(loc, "responses", status)
            if status not in ra or status not in rb:
                self.add("review", "response.status", at,
                         f"Documented status {status!r} {'added' if status in rb else 'removed'}; check client handling.")
            else:
                x, y = self.resolve(ra[status], 0, at), self.resolve(rb[status], 1, at)
                if x is None or y is None:
                    continue
                x, y = obj(x, at), obj(y, at)
                if x.get("headers") != y.get("headers"):
                    self.add("review", "response.headers", ptr(at, "headers"), "Response headers changed.")
                self.content(x.get("content", {}), y.get("content", {}), ptr(at, "content"), False)

    def run(self):
        for d in self.docs:
            validate_root(d)
        old, new = self.docs
        if old["openapi"][:3] != new["openapi"][:3] or old.get("jsonSchemaDialect") != new.get("jsonSchemaDialect"):
            self.add("review", "document.dialect", "", "OpenAPI/JSON Schema dialect changed.")
        if old.get("webhooks") != new.get("webhooks"):
            self.add("review", "document.webhooks", "/webhooks", "Webhooks changed; inspect separately.")
        for d in self.docs:
            obj(d.get("components", {}), "/components")
        if old.get("components", {}).get("securitySchemes") != new.get("components", {}).get("securitySchemes"):
            self.add("review", "document.security", "/components/securitySchemes", "Security scheme definitions changed.")
        for route in sorted(set(old["paths"]) | set(new["paths"])):
            if route.startswith("x-"):
                continue
            loc = ptr("/paths", route)
            self.op = route
            paths = [self.resolve(d["paths"].get(route, {}), n, loc) for n, d in enumerate(self.docs)]
            if None in paths:
                continue
            x, y = (obj(p, loc) for p in paths)
            for verb in sorted((set(x) | set(y)) & METHODS):
                self.op = f"{verb.upper()} {route}"
                at = ptr(loc, verb)
                if verb not in y:
                    self.add("breaking", "operation.removed", at, "Client route is no longer declared.")
                elif verb not in x:
                    self.add("info", "operation.added", at, "New operation.")
                else:
                    self.operation(obj(x[verb], at), obj(y[verb], at), x, y, at)
        return sorted(self.out, key=lambda f: (ORDER[f.level], f.operation, f.location, f.rule, f.message))


def compare(old: dict, new: dict) -> dict:
    """Compare two parsed contracts; never resolve refs outside the supplied documents."""
    items = Inspector(old, new).run()
    return {"report_version": 1,
            "summary": {level: sum(f.level == level for f in items) for level in ORDER},
            "findings": [asdict(f) for f in items]}
