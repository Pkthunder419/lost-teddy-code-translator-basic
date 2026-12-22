#!/usr/bin/env python3
"""Educational, non-executing translation of a small typed scalar language."""
import argparse
import ast
import keyword
import re
import sys
from dataclasses import dataclass

LOW, HIGH = -(2**31), 2**31 - 1
INPUT_LOW, INPUT_HIGH = -10000, 10000
WARNING = ('Contract: every int argument must be an exact integer in [-10000, 10000]; '
           'every bool argument an actual boolean. No runtime input guard is inserted. '
           'Every possible intermediate integer must be provably within Int32; unknown/unsafe '
           'arithmetic, division and modulo are rejected. Output is educational, not general-purpose translation.')
MAX_SOURCE=12000
MAX_TOKENS=1500
class TranslationError(ValueError): pass

def require(condition, reason):
    if not condition: raise TranslationError(reason)

CS_RESERVED=set('abstract as base bool break byte case catch char checked class const continue decimal default delegate do double else enum event explicit extern false finally fixed float for foreach goto if implicit in int interface internal is lock long namespace new null object operator out override params private protected public readonly ref return sbyte sealed short sizeof stackalloc static string struct switch this throw true try typeof uint ulong unchecked unsafe ushort using virtual void volatile while add alias and ascending async await by descending dynamic equals file from get global group init into join let managed nameof nint not notnull nuint on or orderby partial record remove required scoped select set unmanaged value var when where with yield'.split())

def ident(name):
    require(bool(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',name)) and name not in CS_RESERVED and not keyword.iskeyword(name) and not name.startswith('__'), f'Unsupported or reserved identifier: {name}')
    return name

@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple
@dataclass(frozen=True)
class Stmt:
    op: str
    args: tuple
@dataclass(frozen=True)
class Function:
    name: str
    params: tuple
    result: str
    body: tuple

def E(op,*a): return Expr(op,a)
def S(op,*a): return Stmt(op,a)

def typename(t):
    require(t in ('int','bool'), 'Only int and bool types are supported')
    return t

class CSParser:
    token_pattern = re.compile(r'\s+|[A-Za-z_][A-Za-z0-9_]*|[0-9]+|==|!=|<=|>=|&&|\|\||[(){};,=+*\-!<>]')
    def __init__(self, source):
        require(not re.search(r"\+\+|--", source), "C# increment/decrement side effects are unsupported")
        self.tokens=[]; i=0
        while i<len(source):
            m=self.token_pattern.match(source,i)
            require(m is not None, f'Unsupported C# token at character {i+1}')
            token=m.group(); i=m.end()
            if not token.isspace(): self.tokens.append(token)
        require(len(self.tokens)<=MAX_TOKENS,'Too many tokens')
        self.i=0
    def peek(self): return self.tokens[self.i] if self.i<len(self.tokens) else '<end>'
    def pop(self):
        p=self.peek(); require(p!='<end>','Unexpected end of C# source'); self.i+=1; return p
    def eat(self,t):
        if self.peek()==t: self.pop(); return True
        return False
    def expect(self,t): require(self.pop()==t, f'Expected C# token {t!r}')
    def function(self):
        self.eat('public'); self.eat('static')
        result=typename(self.pop()); name=ident(self.pop()); self.expect('('); params=[]
        if self.peek()!=')':
            while True:
                typ=typename(self.pop()); params.append((ident(self.pop()),typ))
                if not self.eat(','): break
        self.expect(')'); body=self.block(); require(self.peek()=='<end>','Only one standalone function is allowed'); return Function(name,tuple(params),result,body)
    def block(self):
        self.expect('{'); stmts=[]
        while self.peek()!='}': stmts.append(self.stmt())
        self.expect('}'); return tuple(stmts)
    def stmt(self):
        p=self.peek()
        if p=='return':
            self.pop(); v=self.expr(); self.expect(';'); return S('return',v)
        if p=='if':
            self.pop(); self.expect('('); v=self.expr(); self.expect(')'); yes=self.block(); self.expect('else'); no=self.block(); return S('if',v,yes,no)
        typ=typename(self.pop()) if p in ('int','bool') else None
        n=ident(self.pop()); self.expect('='); v=self.expr(); self.expect(';'); return S('set',n,typ,v)
    precedence={'||':1,'&&':2,'==':3,'!=':3,'<':4,'>':4,'<=':4,'>=':4,'+':5,'-':5,'*':6}
    def expr(self,minp=0):
        p=self.pop()
        if p in ('!','-','+'):
            lhs=E({'!':'not','-':'neg','+':'pos'}[p],self.expr(7))
        elif p=='(':
            lhs=self.expr(); self.expect(')')
        elif p in ('true','false'):
            lhs=E('bool',p=='true')
        elif re.fullmatch(r'[0-9]+',p):
            require(p=='0' or not p.startswith('0'),'Only canonical decimal integer literals are accepted'); require(len(p)<=10,'Integer literal exceeds Int32'); lhs=E('int',int(p))
        else: lhs=E('name',ident(p))
        while self.precedence.get(self.peek(), -1)>=minp:
            op=self.pop(); rhs=self.expr(self.precedence[op]+1)
            lhs=E({'&&':'and','||':'or'}.get(op,op),lhs,rhs)
        return lhs

PY_BIN={ast.Add:'+',ast.Sub:'-',ast.Mult:'*'}
PY_CMP={ast.Eq:'==',ast.NotEq:'!=',ast.Lt:'<',ast.LtE:'<=',ast.Gt:'>',ast.GtE:'>='}
PY_UN={ast.Not:'not',ast.USub:'neg',ast.UAdd:'pos'}

def py_type(n):
    require(isinstance(n,ast.Name),'Every parameter, result and new local needs an int or bool annotation')
    return typename(n.id)

def py_expr(n):
    if isinstance(n,ast.Constant):
        require(type(n.value) in (int,bool),'Only decimal integer and boolean constants are supported')
        return E('bool' if type(n.value) is bool else 'int',n.value)
    if isinstance(n,ast.Name): return E('name',ident(n.id))
    if isinstance(n,ast.UnaryOp) and type(n.op) in PY_UN: return E(PY_UN[type(n.op)],py_expr(n.operand))
    if isinstance(n,ast.BinOp) and type(n.op) in PY_BIN: return E(PY_BIN[type(n.op)],py_expr(n.left),py_expr(n.right))
    if isinstance(n,ast.BoolOp) and isinstance(n.op,(ast.And,ast.Or)):
        vals=[py_expr(v) for v in n.values]; op='and' if isinstance(n.op,ast.And) else 'or'
        lhs=vals.pop(0)
        for v in vals: lhs=E(op,lhs,v)
        return lhs
    if isinstance(n,ast.Compare):
        require(len(n.ops)==1 and type(n.ops[0]) in PY_CMP,'Only single, non-chained comparisons are supported')
        return E(PY_CMP[type(n.ops[0])],py_expr(n.left),py_expr(n.comparators[0]))
    raise TranslationError(f'Unsupported Python expression: {type(n).__name__}; no calls, division, modulo, indexing, attributes or arbitrary code')

def py_stmt(n):
    if isinstance(n,ast.Return):
        require(n.value is not None,'Return must carry a value'); return S('return',py_expr(n.value))
    if isinstance(n,ast.If):
        require(bool(n.orelse),'Explicit else branch required'); return S('if',py_expr(n.test),tuple(py_stmt(x) for x in n.body),tuple(py_stmt(x) for x in n.orelse))
    if isinstance(n,ast.AnnAssign):
        require(isinstance(n.target,ast.Name) and n.simple==1 and n.value is not None,'Local declaration must be a typed initialized scalar')
        return S('set',ident(n.target.id),py_type(n.annotation),py_expr(n.value))
    if isinstance(n,ast.Assign):
        require(len(n.targets)==1 and isinstance(n.targets[0],ast.Name),'Only single scalar assignment is supported'); return S('set',ident(n.targets[0].id),None,py_expr(n.value))
    raise TranslationError(f'Unsupported Python statement: {type(n).__name__}')

def parse_python(source):
    # Reject alternate integer literal syntax, comments and continuations rather than silently normalize unexpected lexical forms.
    import io, tokenize
    tokens=list(tokenize.generate_tokens(io.StringIO(source).readline)); require(len(tokens)<=MAX_TOKENS,'Too many tokens')
    for t in tokens:
        require(t.type not in (tokenize.STRING,tokenize.COMMENT,tokenize.ERRORTOKEN),'Strings, comments and invalid tokens are unsupported')
        if t.type==tokenize.NUMBER: require(bool(re.fullmatch(r'0|[1-9][0-9]*',t.string)) and len(t.string)<=10,'Only canonical decimal Int32 integer literals are accepted')
    m=ast.parse(source); require(len(m.body)==1 and isinstance(m.body[0],ast.FunctionDef),'Only one standalone Python function is allowed')
    n=m.body[0]; a=n.args
    require(not n.decorator_list and not getattr(n,'type_params',[]) and not a.posonlyargs and not a.kwonlyargs and not a.vararg and not a.kwarg and not a.defaults and not a.kw_defaults,'Decorators, generic, default, variadic and keyword-only parameters are unsupported')
    return Function(ident(n.name),tuple((ident(p.arg),py_type(p.annotation)) for p in a.args),py_type(n.returns),tuple(py_stmt(x) for x in n.body))

@dataclass(frozen=True)
class Value:
    typ: str
    low: int=0
    high: int=0

def bounded(low,high):
    require(LOW<=low<=high<=HIGH, f'Potential Int32 overflow: range [{low}, {high}]; use safer bounded arithmetic')
    return Value('int',low,high)

def check_expr(x,env):
    op,a=x.op,x.args
    if op=='bool': return Value('bool')
    if op=='int': return bounded(a[0],a[0])
    if op=='name':
        require(a[0] in env,f'Unknown/uninitialized scalar {a[0]}'); return env[a[0]]
    l=check_expr(a[0],env)
    if op=='not': require(l.typ=='bool','not/! requires bool'); return Value('bool')
    if op in ('neg','pos'):
        require(l.typ=='int','Unary +/- requires int'); return bounded(-l.high,-l.low) if op=='neg' else l
    r=check_expr(a[1],env)
    if op in ('and','or'):
        require(l.typ==r.typ=='bool','Short-circuit operations require boolean operands'); return Value('bool')
    if op in ('==','!='):
        require(l.typ==r.typ,'Equality requires operands of the same scalar type'); return Value('bool')
    require(l.typ==r.typ=='int',f'{op} requires integer operands')
    if op in ('<','<=','>','>='): return Value('bool')
    if op=='+': return bounded(l.low+r.low,l.high+r.high)
    if op=='-': return bounded(l.low-r.high,l.high-r.low)
    if op=='*':
        products=[u*v for u in (l.low,l.high) for v in (r.low,r.high)]; return bounded(min(products),max(products))
    raise TranslationError(f'Unsupported operation: {op}')

def check_block(body,env,result,in_branch=False):
    require(bool(body),'Empty blocks unsupported'); env=dict(env); returned=False
    for s in body:
        require(not returned,'Unreachable statements after guaranteed return are unsupported')
        a=s.args
        if s.op=='return': require(check_expr(a[0],env).typ==result,'Return type differs from function result'); returned=True
        elif s.op=='set':
            name,decl,x=a; val=check_expr(x,env)
            if decl is not None:
                require(not in_branch,'Declare local variables before branching, not inside branches'); require(name not in env,'Duplicate declaration or parameter shadowing'); require(decl==val.typ,'Local declaration type mismatch')
            else:
                require(name in env,'Assign only previously declared locals or parameters'); require(env[name].typ==val.typ,'Assignment type mismatch')
            env[name]=val
        else:
            cond,yes,no=a; require(check_expr(cond,env).typ=='bool','if condition must be bool')
            ye,yr=check_block(yes,env,result,True); ne,nr=check_block(no,env,result,True)
            if yr and nr: returned=True
            elif yr: env=ne
            elif nr: env=ye
            else:
                env={k:Value('bool') if ye[k].typ=='bool' else bounded(min(ye[k].low,ne[k].low),max(ye[k].high,ne[k].high)) for k in env}
    return env,returned

def validate(f):
    require(len(f.params)<=12,'At most 12 parameters supported')
    env={}
    for name,typ in f.params:
        require(name not in env and name!=f.name,'Duplicate or colliding parameter name')
        env[name]=Value('bool') if typ=='bool' else bounded(INPUT_LOW,INPUT_HIGH)
    _,returned=check_block(f.body,env,f.result)
    require(returned,'Every control path must explicitly return')

EXPL={'return':'Return a value to the caller; the declared result type must match.', 'set':'Declare or update a typed local scalar; assignments are checked for type and integer range.', 'if':'Evaluate a boolean condition, then run exactly one branch.'}

def emit_expr(x,target):
    op,a=x.op,x.args
    if op=='name': return a[0]
    if op=='int': return str(a[0])
    if op=='bool': return ('True' if a[0] else 'False') if target=='python' else ('true' if a[0] else 'false')
    if op in ('not','neg','pos'):
        symbol={'not':'not ' if target=='python' else '!','neg':'-','pos':'+'}[op]; return '('+symbol+emit_expr(a[0],target)+')'
    symbol=({'and':'&&','or':'||'}.get(op,op) if target=='csharp' else op)
    return '('+emit_expr(a[0],target)+' '+symbol+' '+emit_expr(a[1],target)+')'

def emit(f,target):
    py=target=='python'; out=[]; notes=[]
    if py: out.append(f'def {f.name}('+', '.join(f'{n}: {t}' for n,t in f.params)+f') -> {f.result}:')
    else: out.extend([f'public static {f.result} {f.name}('+', '.join(f'{t} {n}' for n,t in f.params)+')','{'])
    notes.append('Function signature: named parameters of explicit int/bool type; callers must honor the displayed bounded-input contract.')
    def block(body,depth):
        pre='    '*depth
        for s in body:
            a=s.args
            if s.op=='return':
                notes.append(f"C#: return {emit_expr(a[0], 'csharp')};  |  Python: return {emit_expr(a[0], 'python')}. {EXPL[s.op]}")
                out.append(pre+'return '+emit_expr(a[0],target)+('' if py else ';'))
            elif s.op=='set':
                name,typ,x=a; lhs=(name+': '+typ if py else typ+' '+name) if typ else name
                cs_lhs=typ+' '+name if typ else name; py_lhs=name+': '+typ if typ else name
                notes.append(f"C#: {cs_lhs} = {emit_expr(x, 'csharp')};  |  Python: {py_lhs} = {emit_expr(x, 'python')}. {EXPL[s.op]}")
                out.append(pre+lhs+' = '+emit_expr(x,target)+('' if py else ';'))
            else:
                c,yes,no=a; expr=emit_expr(c,target)
                notes.append(f"C#: if ({emit_expr(c, 'csharp')})  |  Python: if {emit_expr(c, 'python')}:  {EXPL[s.op]}")
                if py:
                    out.append(pre+'if '+expr+':'); block(yes,depth+1); out.append(pre+'else:'); block(no,depth+1)
                else:
                    out.extend([pre+'if ('+expr+')',pre+'{']); block(yes,depth+1); out.extend([pre+'}',pre+'else',pre+'{']); block(no,depth+1); out.append(pre+'}')
    block(f.body,1)
    if not py: out.append('}')
    return '\n'.join(out)+'\n',tuple(notes)

def translate(source,language):
    require(language in ('csharp','python'),'Language must be csharp or python')
    require(isinstance(source,str) and len(source)<=MAX_SOURCE,'Source is too long or not text')
    require(source.isascii() and all(c in '\t\r\n' or ' '<=c<='~' for c in source),'Only printable ASCII source is supported')
    try:
        f=CSParser(source).function() if language=='csharp' else parse_python(source)
        validate(f)
        result,notes=emit(f,'python' if language=='csharp' else 'csharp')
        return result,notes
    except (SyntaxError,IndentationError,RecursionError,OverflowError,ValueError) as exc:
        if isinstance(exc,TranslationError): raise
        raise TranslationError(f'Malformed or excessively nested source: {exc}') from None
    except Exception as exc:
        import tokenize
        if isinstance(exc,tokenize.TokenError): raise TranslationError(f'Malformed Python tokens: {exc}') from None
        raise

def main(argv=None):
    p=argparse.ArgumentParser(description='Lost Teddy Code Translator Basic — a local educational subset; never executes source.')
    p.add_argument('--from',dest='language',choices=['csharp','python'],required=True)
    p.add_argument('source',nargs='?',help='Source text file; omit to read stdin')
    p.add_argument('--code-only',action='store_true',help='Print only destination code on stdout; contract remains on stderr')
    a=p.parse_args(argv)
    try:
        if a.source:
            with open(a.source,encoding='utf-8') as f: source=f.read(MAX_SOURCE+1)
        else: source=sys.stdin.read(MAX_SOURCE+1)
        result,notes=translate(source,a.language)
    except (OSError,UnicodeError,TranslationError) as e:
        print(f'Not translated: {e}',file=sys.stderr); return 2
    print(WARNING,file=sys.stderr)
    if a.code_only: print(result,end='')
    else:
        print('--- ORIGINAL ---'); print(source.rstrip()); print('--- TRANSLATION ---'); print(result,end='')
        print('--- EXPLANATION ---')
        for i,note in enumerate(notes,1): print(f'{i}. {note}')
        print('Operators retain grouping; boolean and/or short-circuit; no arithmetic wraps or changes integer division semantics.')
    return 0
if __name__=='__main__': raise SystemExit(main())
