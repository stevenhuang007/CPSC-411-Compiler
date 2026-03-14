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

literal / 1 : $1

primary / 1 : $1
primary / 3 : $2

postfixexpression / 1 : $1
unaryexpression / 1 : $1

multiplicativeexpression / 1 : $1
multiplicativeexpression / 3 with '*' : MUL($1, $3)
multiplicativeexpression / 3 with '/' : DIV($1, $3)

additiveexpression / 1 : $1
additiveexpression / 3 with '+' : ADD($1, $3)
additiveexpression / 3 with '-' : SUB($1, $3)

unaryexpression / 2 with '-' : UMINUS($2)

equalityexpression / 3 with '==' : EQ($1, $3)
equalityexpression / 3 with '!=' : NEQ($1, $3)

relationalexpression / 1 : $1
equalityexpression / 1 : $1
conditionalandexpression / 1 : $1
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

class MyASTView(cpsc411.ASTView):
    def v_lineno(self, lineno):
        return f'line {lineno}'

class LabelTraversal(cpsc411.ASTTraversal):
    def __init__(self, ast):
        self.n = 1
        super().__init__(ast)
    
    def default(self, node):
        node.num = self.n
        self.n += 1

class LabelView(cpsc411.ASTView):
    def v_num(self, attr):
        return f'num={attr}'

class NumTraversal(cpsc411.ASTTraversal):
    def n_NUMBER(self, node):
        print(f'seen number node with attr {node.attr}')
    
    def n_NUMBER_exit(self, node):
        print(f'exiting number node with attr {node.attr}')

class SymbolTable:
    def __init__(self):
        self.scopes = [{}] # list of dicts, each dict is a scope
        self._init_predefined()

    def open_scope(self):
        # pushes a new local scope onto the stack
        self.scopes.append({})
    
    def close_scope(self):
        # pops the current local scope off the stack
        if len(self.scopes) > 1:
            self.scopes.pop()
        else:
            raise Exception('Cannot close global scope')
        
    def define(self, name, attributes):
        # defines a new symbol in the current scope
        top_scope = self.scopes[-1]
        if name in top_scope:
            return False # symbol already defined in current scope
        top_scope[name] = attributes
        return True
    
    def lookup(self, name):
        # looks up a symbol by name, starting from the current scope and moving outward
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None # symbol not found

    def _init_predefined(self):
        # loads the J-- built-in functions into the bottom of the scope
        self.define("getchar", {'kind': 'func', 'params': [],          'return': 'int'})
        self.define("halt",    {'kind': 'func', 'params': [],          'return': 'void'})
        self.define("printb",  {'kind': 'func', 'params': ['boolean'], 'return': 'void'})
        self.define("printc",  {'kind': 'func', 'params': ['int'],     'return': 'void'})
        self.define("printi",  {'kind': 'func', 'params': ['int'],     'return': 'void'})
        self.define("prints",  {'kind': 'func', 'params': ['string'],  'return': 'void'})

class Pass1(cpsc411.ASTTraversal):
    def __init__(self, ast, symtab):
        super().__init__(ast)
        self.symtab = symtab
        self.main_count = 0  # keep track of how many main declarations we see, should be exactly 1

    def n_globVarDecl(self, node):
        # catch variable declarations at the global level 
        var_type = node[0].attr
        var_name = node[1].attr
        
        # try to keep track of the variable in the symbol table
        success = self.symtab.define(var_name, {'kind': 'var', 'type': var_type})
        if not success:
            print(f"error: '{var_name}' redefined at or near line {node.lineno}", file=sys.stderr)
            sys.exit(1)

    def n_maindecl(self, node):
        # catches the main function
        self.main_count += 1

        # check if main has parameters
        main_declarator = node[0]
        if len(main_declarator) > 1:
            util.error("main declaration can't have parameters", node.lineno)
            sys.exit(1)
        
        # define main in the global symbol table
        success = self.symtab.define("main", {'kind': 'func', 'params': [], 'return': 'void'})
        if not success:
            util.error("multiple main declarations found", node.lineno)
            sys.exit(1)

    def n_funcDecl(self, node):
        # catches regular function declarations
        func_header = node[0]
        ret_type = func_header[0].attr
        
        func_declarator = func_header[1]
        func_name = func_declarator[0].attr
        
        param_types = []
     
        if len(func_declarator) > 1:
            formals = func_declarator[1]
            for formal in formals: # iterate directly over the node to get its children
                param_types.append(formal[0].attr)
                
        # define the function in the symbol table
        success = self.symtab.define(func_name, {'kind': 'func', 'params': param_types, 'return': ret_type})
        if not success:
            print(f"error: '{func_name}' redefined at or near line {node.lineno}", file=sys.stderr)
            sys.exit(1)

class Pass2(cpsc411.ASTTraversal):
    def __init__(self, ast, symtab):
        super().__init__(ast)
        self.symtab = symtab

    def n_funcDecl(self, node):
        # entering a function opens a new scope for its body, and parameters are defined in that scope 
        self.symtab.open_scope()
        
        # define the parameters in the new scope
        func_declarator = node[0][1]
        if len(func_declarator) > 1:
            for formal in func_declarator[1]:
                self.symtab.define(formal[1].attr, {'kind': 'var', 'type': formal[0].attr})
    
    def n_block(self, node):
        # entering a block { opens a new scope
        self.symtab.open_scope()
        
    def n_block_exit(self, node):
        # exiting a block } closes the current scope
        self.symtab.close_scope()

class Pass3(cpsc411.ASTTraversal):
    def __init__(self, ast, symtab):
        super().__init__(ast)
        self.symtab = symtab

    def n_funcCall(self, node):
        # checks function calls for correct number and types of arguments
        func_name = node[0].attr
        
        # look up the function in the symbol table
        func_info = self.symtab.lookup(func_name)
        
        # if the function doesn't exist, that's a different error 
        if not func_info or func_info['kind'] != 'func':
            return
            
        # get the expected parameter types from the symbol table
        expected_params = func_info['params']
        
        # get the actual parameter types provided in the call
        actual_args = node[1] if len(node) > 1 else []
        
        # number of arguments doesn't match
        if len(expected_params) != len(actual_args):
            util.error("number/type of arguments doesn't match function declaration", node.lineno)
            sys.exit(1)

class Pass4(cpsc411.ASTTraversal):
    def __init__(self, ast, symtab):
        super().__init__(ast)
        self.symtab = symtab

    def n_funcDecl(self, node):
        # checks if the function has a return statement if it's non-void
        func_header = node[0]
        ret_type = func_header[0].attr
        func_name = func_header[1][0].attr
        block_node = node[1]
        
        # must have a return statement if the function is non-void
        if ret_type != 'void':
            if not self._has_return(block_node):
                print(f"error: no return statement in non-void function '{func_name}'", file=sys.stderr)
                sys.exit(1)

    def _has_return(self, node):
        # helper function to check if a return statement exists anywhere inside a given node 
        # if it's not an AST node, ignore it
        if not hasattr(node, 'type'):
            return False
            
        # found a return statement
        if node.type == 'returnStmt':
            return True
            
        # check all the children of this node
        for child in node:
            if self._has_return(child):
                return True
                
        return False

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
    
    symtab = SymbolTable()
    
    pass1 = Pass1(ast, symtab)
    pass1.postorder()

    # check that we saw exactly one main declaration
    if pass1.main_count == 0:
        print("error: no main declaration found", file=sys.stderr)
        sys.exit(1)
    
    pass2 = Pass2(ast, symtab)
    pass2.preorder() # scope management is top-down, so we want to visit parent nodes before their children.

    pass3 = Pass3(ast, symtab)
    pass3.postorder() # type checking is bottom-up

    pass4 = Pass4(ast, symtab)
    pass4.postorder() # return statement checking is also bottom-up

    trav = LabelTraversal(ast) 
    trav.preorder()

    print(ast)

    view = LabelView(ast)
    view.png('ast.png')
    # view.x11()

