"""
CPSC 411 - Milestone 1: Lexical Analyzer
"""

import sys
sys.path.insert(0, '/home/profs/aycock/411/lib/antlr4/python3.13')

import util
import antlr4
from Lexer import Lexer
from antlr4.error.ErrorListener import ErrorListener
from Parser import Parser
import cpsc411
from semantic import SymbolTable, ParentTraversal, Pass1, Pass2, Pass3, Pass4, LabelTraversal, LabelView
from codegen import CodeGen

SHAPESPEC = '''
// Passthroughs
type / 1       : $1
identifier / 1 : $1

// Global Declarations
variabledeclaration / 3 : globVarDecl($1, $2)
globaldeclaration / 1 : $1
globaldeclarations / 1 : program($1)
globaldeclarations / 2 : $1 +($2)

// Functions and Parameters
functiondeclarator / 3 : functiondeclarator($1)
functiondeclarator / 4 : functiondeclarator($1, $3)
functionheader / 2 : functionheader($1, $2)
functiondeclaration / 2 : funcDecl($1, $2)

mainfunctiondeclarator / 3 : mainfunctiondeclarator($1)
mainfunctiondeclarator / 4 : mainfunctiondeclarator($1, $3)
mainfunctiondeclaration / 2 : maindecl($1, $2)

formalparameter / 2 : formal($1, $2)
formalparameterlist / 1 : formals($1)
formalparameterlist / 3 : $1 +($3)

functioninvocation / 4 : funcCall($1, $3)
functioninvocation / 3 : funcCall($1)
argumentlist / 1 : actuals($1)
argumentlist / 3 : $1 +($3)

// Blocks and Statements
block / 2: block
block / 3 : block($2)
blockstatement / 1 : $1
blockstatements / 1 : blockstatements($1)
blockstatements / 2 : $1 +($2)

// Statements
// 1 child
statement / 1 with ';' : nullStmt
statement / 1 : $1

// 2 children
statement / 2 with 'return' : returnStmt
statement / 2 with 'break' : breakStmt
statement / 2 : exprStmt($1)

// 3 children
statement / 3 with 'return' : returnStmt($2)

// 5+ children
statement / 5 with 'if' : ifStmt($3, $5)
statement / 7 with 'if' : ifElseStmt($3, $5, $7)
statement / 5 with 'while' : whileStmt($3, $5)


// Expressions
statementexpression / 1 : $1

literal / 1 with 'true' : TRUE
literal / 1 with 'false' : FALSE
literal / 1 : $1

primary / 1 : $1
primary / 3 : $2

postfixexpression / 1 : $1

unaryexpression / 2 with '-' : UMINUS($2)
unaryexpression / 2 with '!' : NOT($2)
unaryexpression / 1 : $1

multiplicativeexpression / 3 with '*' : MUL($1, $3)
multiplicativeexpression / 3 with '/' : DIV($1, $3)
multiplicativeexpression / 1 : $1

additiveexpression / 3 with '+' : ADD($1, $3)
additiveexpression / 3 with '-' : SUB($1, $3)
multiplicativeexpression / 3 with '%' : MOD($1, $3)
additiveexpression / 1 : $1

equalityexpression / 3 with '==' : EQ($1, $3)
equalityexpression / 3 with '!=' : NEQ($1, $3)
equalityexpression / 1 : $1

relationalexpression / 3 with '<' : LT($1, $3)
relationalexpression / 3 with '>' : GT($1, $3)
relationalexpression / 3 with '<=' : LE($1, $3)
relationalexpression / 3 with '>=' : GE($1, $3)
relationalexpression / 1 : $1

conditionalandexpression / 3 with '&&' : AND($1, $3)
conditionalandexpression / 1 : $1

conditionalorexpression / 3 with '||' : OR($1, $3)
conditionalorexpression / 1 : $1

assignmentexpression / 1 : $1
assignment / 3 with '=' : ASSIGN($1, $3)
expression / 1 : $1

// Start
start / 1: program
start / 2: $1
'''

# class to handle warnings
class MyWarningListener(ErrorListener):
    def syntaxError(self, recognizer, offendingSymbol, line, col, msg, e):
        util.warning('unknown char', line)

# class to handle parser errors
class MyErrorListener(ErrorListener):
    def syntaxError(self, recognizer, offendingSymbol, line, col, msg, e):
        util.error(msg, line)

if __name__ == '__main__':
    # check command line args
    if len(sys.argv) != 2:
        print(f'usage: python3 {sys.argv[0]} file', file=sys.stderr)
        sys.exit(1)
    
    filename = sys.argv[1] # get filename from command line
    
    # create input stream from file
    try:
        fstream = antlr4.FileStream(filename, encoding='latin-1')
    except FileNotFoundError:
        print(f'{filename}: No such file or directory')
        sys.exit(1)

    # give input stream to a new scanner instance
    scanner = Lexer(fstream)

    # remove any existing error listeners and add ours
    scanner.removeErrorListeners()
    scanner.addErrorListener(MyWarningListener())
    
    tstream = antlr4.CommonTokenStream(scanner) # create token stream from scanner
    parser = Parser(tstream) # create parser instance
    parser.removeErrorListeners() # remove default error listeners
    parser.addErrorListener(MyErrorListener()) # add our error listener

    cst = parser.start() # start parsing and get the CST

    shaper = cpsc411.ASTShaper(SHAPESPEC) # create a shaper instance
    ast = shaper.shapetree(cst) # shape the CST into an AST

    stitcher = ParentTraversal(ast)
    stitcher.preorder()
    
    symtab = SymbolTable()
    
    pass1 = Pass1(ast, symtab)
    pass1.postorder()

    # check that we saw exactly one main declaration
    if pass1.main_count == 0:
        print("error: no main declaration found", file=sys.stderr)
        sys.exit(1)
    
    pass2 = Pass2(ast, symtab)
    pass2.preorder() # scope management is top-down, so we want to visit parent nodes before their children

    pass3 = Pass3(ast, symtab)
    pass3.postorder() # type checking is bottom-up

    pass4 = Pass4(ast, symtab)
    pass4.postorder() # return statement checking is also bottom-up

    trav = LabelTraversal(ast) 
    trav.preorder()

    # view = LabelView(ast)
    # view.txt()
    # view.png('ast.png')
    # view.x11()

    codegen = CodeGen(ast, symtab)
    codegen.generate()

