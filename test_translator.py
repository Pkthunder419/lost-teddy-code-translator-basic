import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from translator import translate, TranslationError, WARNING

ROOT=Path(__file__).resolve().parent
CS='''public static int Score(int x, int y, bool boost) {
    int n = x + y * 2;
    if (boost && x >= 5) { n = n + 3; }
    else { n = n - 2; }
    return n;
}'''
PY='''def Score(x: int, y: int, boost: bool) -> int:
    n: int = x + y * 2
    if boost and x >= 5:
        n = n + 3
    else:
        n = n - 2
    return n
'''
class TranslatorTest(unittest.TestCase):
    def test_bidirectional_roundtrip(self):
        p,_=translate(CS,'csharp'); c,_=translate(PY,'python')
        self.assertEqual(translate(c,'csharp')[0],p)
        self.assertEqual(translate(p,'python')[0],c)
        self.assertIn('(x + (y * 2))',p)
        self.assertIn('(boost && (x >= 5))',c)
    def test_synthetic_python_runtime(self):
        # Execute only fixture output generated from the hardcoded source above.
        p,_=translate(CS,'csharp')
        fixture=p+'''\nassert Score(5, 2, True) == 12\nassert Score(4, 2, True) == 6\nassert Score(5, 2, False) == 7\nassert Score(-10000, -10000, True) == -30002\nassert Score(10000, 10000, True) == 30003\nprint("synthetic fixture OK")\n'''
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'generated_fixture.py'; path.write_text(fixture)
            proc=subprocess.run([sys.executable,str(path)],capture_output=True,text=True,check=True)
            self.assertEqual(proc.stdout.strip(),'synthetic fixture OK')
    def test_nested_branches(self):
        py='''def Choose(x: int, flag: bool) -> int:
    if flag:
        if x < 0:
            return -x
        else:
            return x
    else:
        return 0
'''
        c,_=translate(py,'python'); self.assertEqual(translate(translate(c,'csharp')[0],'python')[0],c); self.assertIn('return (-x);',c)
    def test_branch_merge(self):
        c='int Choose(int x, bool b) { int n=0; if(b){n=x*2;}else{n=x*3;} return n+5; }'
        self.assertIn('return (n + 5)',translate(c,'csharp')[0])
    def test_return_one_branch(self):
        p='def f(x: int, flag: bool) -> int:\n    n: int = 0\n    if flag:\n        return x\n    else:\n        n=5\n    return n\n'
        self.assertIn('return n;',translate(p,'python')[0])
    def test_boolean_precedence(self):
        c='bool f(bool a, bool b, bool c) { return a || b && !c; }'
        self.assertIn('(a or (b and (not c)))',translate(c,'csharp')[0])
        p='def f(a: bool, b: bool, c: bool) -> bool:\n    return a and (b or not c)\n'
        self.assertIn('(a && (b || (!c)))',translate(p,'python')[0])
    def test_safe_int_edges(self):
        for c in ['int f() { return 2147483647; }','int f() { return -2147483647 - 1; }','int f(int x) { return x*x; }','int f(int x) { return -(x+1); }']:
            with self.subTest(c=c): self.assertTrue(translate(c,'csharp')[0])
    def test_csharp_rejections(self):
        rejected=[
            'int f(int x) { return x / 2; }','int f(int x) { return x % 2; }',
            'int f() { return 2147483647 + 1; }','int f(int x) { return x*x*x; }',
            'int f(int x) { return --x; }','int f(int x) { return ++x; }',
            'bool f(int x) { return x; }','int f(bool b) { return b + 1; }',
            'int f(int x) { if(x){return x;}else{return 0;} }',
            'int f(int x) { if(x < 0){return x;} }','int f() { return System.Exit(0); }',
            'int f() { return 1; } int g() { return 2; }','int f() { return 01; }',
            'int f() { int x = y; return x; }','int f() { x=1; return x; }',
            'int f() { if(true){int x=1; return x;}else{return 0;} }',
            'int f() { return 1; return 2; }','int f(int x, int x) {return x;}',
            'int f() { return 2','int f() { return 1; } // comment',
            'int f(int x) { return x + 2147483647; }','int f(){return 2147483648;}',
            'int f(){return 0; }\x00','int f() { return (1; }',
            'int f(bool a, int x) { return a && x; }','bool f(bool x) { return x == 1; }',
        ]
        for c in rejected:
            with self.subTest(c=c): self.assertRaises(TranslationError,translate,c,'csharp')
    def test_python_rejections(self):
        rejected=[
            'def f(x: int) -> int:\n    return x // 2', 'def f(x: int) -> int:\n    return x / 2',
            'def f(x: int) -> int:\n    return x % 2','def f(x: int) -> bool:\n    return 1 < x < 5',
            'def f(x: int) -> int:\n    return x*x*x','def f() -> int:\n    return 0x10',
            'def f() -> int:\n    return 1_000','def f() -> int:\n    return 2**3',
            'def f(x) -> int:\n    return x','def f(x: int):\n    return x',
            'def f(x: int) -> int:\n    y=4\n    return y','def f(x: int)->int:\n    return not x',
            'def f(x: int)->int:\n    return __import__("os").system("echo unsafe")',
            'def f(x: int)->int:\n    return eval(x)','def f(x: int)->int:\n    return x[0]',
            'def f(x: int=3)->int:\n    return x','@other\ndef f(x:int)->int:\n    return x',
            'def f(x:int)->int:\n    return x\nprint(1)','def f(x:int)->int:\n   if True:\n      return x',
            'def f(x:int)->int:\n    if True:\n        y:int=1\n        return y\n    else:\n        return x',
            'def f(x:int)->int:\n    return x # comment','def f(x:int)->int:\n    return (',
            'def f(x:int)->int:\n    return x and 1','def f(x:int)->int:\n    return True',
            'def f(x:int)->int:\n    return 1\n    return 2','def f(x:int)->int:\n    return 999999999999999999999',
        ]
        for p in rejected:
            with self.subTest(p=p): self.assertRaises(TranslationError,translate,p,'python')
    def test_cli_entrypoint(self):
        run=lambda source,*args: subprocess.run([sys.executable,str(ROOT/'translator.py'),*args],input=source,capture_output=True,text=True)
        good=run(CS,'--from','csharp'); self.assertEqual(good.returncode,0); self.assertIn('--- EXPLANATION ---',good.stdout); self.assertIn('[-10000, 10000]',good.stderr)
        good=run(PY,'--from','python','--code-only'); self.assertEqual(good.returncode,0); self.assertTrue(good.stdout.startswith('public static int Score')); self.assertIn(WARNING,good.stderr)
        bad=run('def f()->int:\n    return eval(1)','--from','python'); self.assertEqual(bad.returncode,2); self.assertEqual(bad.stdout,''); self.assertIn('Not translated',bad.stderr)
    def test_limits(self):
        self.assertRaises(TranslationError,translate,' '*12001,'csharp')
        self.assertRaises(TranslationError,translate,'int f(){return '+'('*800+'1'+')'*800+';}','csharp')
        self.assertRaises(TranslationError,translate,'def f()->int:\n    return '+'('*800+'1'+')'*800,'python')
if __name__=='__main__': unittest.main()
