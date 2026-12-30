"""Original Willay Python-shaped pure-core experiment. No host execution.
The declared labels record provenance, not authenticity or mathematical proof.
"""
from __future__ import annotations
import ast, hashlib, json, re
from dataclasses import dataclass
from fractions import Fraction
LABELS=frozenset({"Synthetic","Reported","Measured","Unavailable"})
MAX_SOURCE=8192
MAX_NODES=256
MAX_BITS=256
MAX_FUEL=512
MAX_DEPTH=16
NAME=re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
class CoreError(ValueError):pass
def require(ok,reason):
    if not ok:raise CoreError(reason)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(d):return json.dumps(d,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
@dataclass(frozen=True)
class Value:
    data:Fraction|bool|None
    labels:frozenset[str]
    reason:str|None=None
    def __post_init__(self):
        require(type(self.labels) is frozenset and self.labels and self.labels<=LABELS,"INVALID_LABEL")
        require((self.data is None)==("Unavailable" in self.labels),"UNAVAILABLE_SHAPE")
        if self.data is None:require(isinstance(self.reason,str) and 0<len(self.reason)<=128,"INVALID_REASON")
        else:
            require(self.reason is None,"INVALID_REASON")
            require(type(self.data) in (Fraction,bool),"INVALID_VALUE")
            if type(self.data) is Fraction:
                require(max(self.data.numerator.bit_length(),self.data.denominator.bit_length())<=MAX_BITS,"NUMERIC_BOUND")
    def obj(self):
        data=([self.data.numerator,self.data.denominator] if type(self.data) is Fraction else self.data)
        return {"data":data,"labels":sorted(self.labels),"reason":self.reason}
def unavailable(reason,labels=frozenset()):
    return Value(None,frozenset(labels)|{"Unavailable"},reason)
def tagged(v,labels):
    return Value(v.data,v.labels|frozenset(labels),v.reason)
def number(v):return type(v.data) is Fraction
def truth(v):return type(v.data) is bool
ALLOWED=(ast.Module,ast.FunctionDef,ast.arguments,ast.arg,ast.Assign,ast.Return,ast.If,ast.Name,ast.Load,ast.Store,ast.Constant,ast.BinOp,ast.UnaryOp,ast.Compare,ast.Call,ast.Add,ast.Sub,ast.Mult,ast.Div,ast.USub,ast.UAdd,ast.Not,ast.Eq,ast.NotEq,ast.Lt,ast.LtE,ast.Gt,ast.GtE)
class Program:
    def __init__(self,source):
        require(type(source) is str and source.isascii() and 0<len(source)<=MAX_SOURCE,"SOURCE_BOUND")
        try:module=ast.parse(source,mode="exec")
        except (SyntaxError,RecursionError):raise CoreError("INVALID_SYNTAX") from None
        nodes=list(ast.walk(module));require(len(nodes)<=MAX_NODES,"NODE_BOUND")
        for n in nodes:require(type(n) in ALLOWED,"UNSUPPORTED_SYNTAX")
        require(1<=len(module.body)<=16 and all(type(n) is ast.FunctionDef for n in module.body),"FUNCTION_ONLY")
        functions={}
        for f in module.body:
            require(NAME.fullmatch(f.name) and f.name not in functions,"INVALID_FUNCTION")
            a=f.args
            require(not (f.decorator_list or f.returns or f.type_comment or getattr(f,"type_params",[]) or a.posonlyargs or a.vararg or a.kwarg or a.kwonlyargs or a.defaults or a.kw_defaults),"UNSUPPORTED_SIGNATURE")
            names=[x.arg for x in a.args];require(len(names)<=8 and len(set(names))==len(names) and all(NAME.fullmatch(x) for x in names) and all(x.annotation is None for x in a.args),"INVALID_ARGUMENT")
            functions[f.name]=f
        for n in nodes:
            if type(n) is ast.Name:require(NAME.fullmatch(n.id),"INVALID_IDENTIFIER")
            if type(n) is ast.Constant:require(type(n.value) in (int,bool) and (type(n.value) is bool or n.value.bit_length()<=MAX_BITS),"INVALID_LITERAL")
            if type(n) is ast.Assign:require(len(n.targets)==1 and type(n.targets[0]) is ast.Name and n.targets[0].id not in functions,"INVALID_ASSIGNMENT")
            if type(n) is ast.Return:require(n.value is not None,"MISSING_RETURN_VALUE")
            if type(n) is ast.Call:require(type(n.func) is ast.Name and n.func.id in functions and not n.keywords and len(n.args)<=8,"UNSUPPORTED_CALL")
            if type(n) is ast.Compare:require(len(n.ops)==1 and len(n.comparators)==1,"UNSUPPORTED_COMPARISON")
        # No nested functions: the parser walks every branch, not only executed ones.
        require(sum(type(n) is ast.FunctionDef for n in nodes)==len(module.body),"NESTED_FUNCTION")
        self.source_sha256=sha(source.encode());self.functions=functions
    def run(self,function,inputs,fuel=MAX_FUEL):
        require(type(function) is str and function in self.functions and type(inputs) is tuple and len(inputs)<=8 and all(type(v) is Value for v in inputs),"INVALID_INPUT")
        require(type(fuel) is int and 1<=fuel<=MAX_FUEL,"INVALID_FUEL")
        engine=Engine(self.functions,fuel)
        result=engine.call(function,inputs,frozenset(),0)
        body={"schema":"szl.willay.pure-core-fixture/v1","program_sha256":self.source_sha256,"function":function,"input_sha256":sha(canon([x.obj() for x in inputs])),"value":result.obj(),"fuel_limit":fuel,"steps":fuel-engine.fuel,"evidence_type":"DECLARED_PROVENANCE_ONLY","proof_verified":False,"measurement_verified":False,"execution_authority":"NONE","production_authority":"NONE","status":"REVIEW_ONLY"}
        return {**body,"receipt_sha256":sha(canon(body))}
class Engine:
    def __init__(self,functions,fuel):self.functions=functions;self.fuel=fuel;self.observed=[]
    def tick(self):
        if self.fuel<=0:raise CoreError("FUEL_EXHAUSTED")
        self.fuel-=1
    def call(self,name,args,control,depth):
        all_labels=control|frozenset().union(*(a.labels for a in args))
        if depth>=MAX_DEPTH:return unavailable("CALL_DEPTH",all_labels)
        f=self.functions[name]
        if len(args)!=len(f.args.args):return unavailable("CALL_ARITY",all_labels)
        if any(a.data is None for a in args):return unavailable("INPUT_UNAVAILABLE",all_labels)
        env=dict(zip((a.arg for a in f.args.args),args))
        self.observed.append(all_labels)
        try:
            result,active=self.block(f.body,env,all_labels,depth)
            return tagged(result,active) if result is not None else unavailable("NO_RETURN",active|self.observed[-1])
        except CoreError as e:
            return unavailable(str(e),self.observed[-1])
        finally:
            self.observed.pop()
    def block(self,stmts,env,control,depth):
        for n in stmts:
            self.tick()
            if type(n) is ast.Assign:
                value=tagged(self.expr(n.value,env,control,depth),control)
                if value.data is None:return value,control
                env[n.targets[0].id]=value
            elif type(n) is ast.Return:
                return tagged(self.expr(n.value,env,control,depth),control),control
            elif type(n) is ast.If:
                v=self.expr(n.test,env,control,depth);control=control|v.labels
                if v.data is None:return unavailable("CONDITION_UNAVAILABLE",control),control
                if not truth(v):return unavailable("CONDITION_NOT_BOOLEAN",control),control
                r,control=self.block(n.body if v.data else n.orelse,env,control,depth)
                if r is not None:return r,control
            else:raise CoreError("UNSUPPORTED_STATEMENT")
        return None,control
    def expr(self,n,env,control,depth):
        # On exceptional exits retain every evaluated operand/control label in this call.
        self.observed[-1] |= control
        result=self._expr(n,env,control,depth)
        self.observed[-1] |= result.labels
        return result
    def _expr(self,n,env,control,depth):
        self.tick(); t=type(n)
        if t is ast.Constant:return Value(n.value if type(n.value) is bool else Fraction(n.value),control|{"Synthetic"})
        if t is ast.Name:return tagged(env[n.id],control) if n.id in env else unavailable("UNDEFINED_NAME",control)
        if t is ast.Call:
            return self.call(n.func.id,tuple(self.expr(x,env,control,depth) for x in n.args),control,depth+1)
        if t is ast.UnaryOp:
            v=self.expr(n.operand,env,control,depth)
            if v.data is None:return v
            if type(n.op) is ast.Not and truth(v):return Value(not v.data,v.labels)
            if type(n.op) in (ast.USub,ast.UAdd) and number(v):return Value(-v.data if type(n.op) is ast.USub else v.data,v.labels)
            return unavailable("UNARY_TYPE",v.labels)
        if t in (ast.BinOp,ast.Compare):
            a=self.expr(n.left,env,control,depth)
            b=self.expr(n.right if t is ast.BinOp else n.comparators[0],env,control,depth)
            labels=a.labels|b.labels|control
            if a.data is None or b.data is None:return unavailable("OPERAND_UNAVAILABLE",labels)
            if not (number(a) and number(b)):return unavailable("OPERAND_TYPE",labels)
            x,y=a.data,b.data
            try:
                op=type(n.op) if t is ast.BinOp else type(n.ops[0])
                if op is ast.Add:z=x+y
                elif op is ast.Sub:z=x-y
                elif op is ast.Mult:z=x*y
                elif op is ast.Div:
                    if y==0:return unavailable("DIVISION_BY_ZERO",labels)
                    z=x/y
                elif op is ast.Eq:z=x==y
                elif op is ast.NotEq:z=x!=y
                elif op is ast.Lt:z=x<y
                elif op is ast.LtE:z=x<=y
                elif op is ast.Gt:z=x>y
                elif op is ast.GtE:z=x>=y
                else:raise CoreError("UNSUPPORTED_OPERATOR")
                return Value(z,labels)
            except CoreError as e:return unavailable(str(e),labels)
        raise CoreError("UNSUPPORTED_EXPRESSION")
