# symbol table and semantic logic file
import sys
import util
import cpsc411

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
    
    def v_parent(self, attr):
        return None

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
            raise Exception('cannot close global scope')
        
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

class ParentTraversal(cpsc411.ASTTraversal):
    def default(self, node):
        for child in node:
            if hasattr(child, 'type'): # link actual AST nodes
                child.parent = node

class Pass1(cpsc411.ASTTraversal):
    def __init__(self, ast, symtab):
        super().__init__(ast)
        self.symtab = symtab
        self.main_count = 0  # keep track of how many main declarations we see, should be exactly 1

    def n_globVarDecl(self, node):
        # check if this is a global variable
        parent_type = getattr(getattr(node, 'parent', None), 'type', None)
        
        if parent_type == 'program':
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
        
        # define main in the global symbol table
        success = self.symtab.define("main", {'kind': 'func', 'params': [], 'return': 'void'})
        if not success:
            util.error("multiple main declarations found", node.lineno)   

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
        self.symtab.open_scope()
        func_declarator = node[0][1]
        if len(func_declarator) > 1:
            for formal in func_declarator[1]:
                self.symtab.define(formal[1].attr, {'kind': 'var', 'type': formal[0].attr})

    def n_funcDecl_exit(self, node):
        self.symtab.close_scope()

    def n_maindecl(self, node):
        self.symtab.open_scope()

    def n_maindecl_exit(self, node):
        self.symtab.close_scope()

    def n_globVarDecl(self, node):
        # check if this is a global variable
        parent_type = getattr(getattr(node, 'parent', None), 'type', None)
        if parent_type == 'program':
            return # skip, handled in pass 1

        try:
            p1 = node.parent       # blockstatements
            p2 = p1.parent         # block
            p3 = p2.parent         # the structural node containing the block

            if p3.type not in ['funcDecl', 'maindecl']:
                print(f"error: local declaration not in outermost block at or near line {node.lineno}", file=sys.stderr)
                sys.exit(1)

            # if it passed the check, define it in the current scope
            var_type = node[0].attr
            var_name = node[1].attr
            success = self.symtab.define(var_name, {'kind': 'var', 'type': var_type})
            if not success:
                print(f"error: '{var_name}' redefined at or near line {node.lineno}", file=sys.stderr)
                sys.exit(1)
        except AttributeError:
            pass 

    def n_block(self, node):
        # only open a new scope if it's a nested block
        if getattr(node, 'parent', None) and node.parent.type not in ['funcDecl', 'maindecl']:
            self.symtab.open_scope()
        
    def n_block_exit(self, node):
        if getattr(node, 'parent', None) and node.parent.type not in ['funcDecl', 'maindecl']:
            self.symtab.close_scope()

class Pass3(cpsc411.ASTTraversal):
    def __init__(self, ast, symtab):
        super().__init__(ast)
        self.symtab = symtab

        self.math_ops = ['ADD', 'SUB', 'MUL', 'DIV']
        self.logic_ops = ['EQ', 'NEQ', 'LT', 'GT', 'LE', 'GE']
    
    def n_ID(self, node):
        # look up the id in the symbol table to find out what type it is
        sym = self.symtab.lookup(node.attr)
        if not sym:
            node.sig = 'unknown' 
            return
            
        if sym['kind'] == 'var':
            node.sig = sym['type'] # something like 'int' or 'boolean'
        elif sym['kind'] == 'func':
            # a function with no params becomes 'f()'
            params = ','.join(sym['params'])
            node.sig = f"f({params})"

    def n_NUMBER(self, node):
        node.sig = 'int'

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
    
    def n_ADD(self, node):
        # grab the types of the left and right children
        left_type = getattr(node[0], 'sig', 'unknown')
        right_type = getattr(node[1], 'sig', 'unknown')
        
        # add only works on ints
        if left_type != 'int' or right_type != 'int':
            print(f"error: operands to + must be ints at or near line {node.lineno}", file=sys.stderr)
            sys.exit(1)
            
        # if it passes, the result of add is an int
        node.sig = 'int'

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

    def n_returnStmt(self, node):
        # look up the tree to find which function owns this return statement
        current = node
        while current is not None and current.type not in ['funcDecl', 'maindecl']:
            current = getattr(current, 'parent', None)

        if not current:
            return # Should never happen with a valid AST

        # figure out what type this function is supposed to return
        if current.type == 'maindecl':
            expected_type = 'void' # main is always void
        else:
            func_header = current[0]
            expected_type = func_header[0].attr 

        # check if it's trying to return a value
        has_return_value = len(node) > 0

        # void functions cannot return values
        if expected_type == 'void' and has_return_value:
            print(f"error: this function can't return a value at or near line {node.lineno}", file=sys.stderr)
            sys.exit(1)
        
        # non-void functions must return values
        if expected_type != 'void' and not has_return_value:
            print(f"error: this function must return a value at or near line {node.lineno}", file=sys.stderr)
            sys.exit(1)

        # returned value must match the function's expected return type
        if expected_type != 'void' and has_return_value:
            # Grab the signature that Pass3 attached to the child node
            actual_type = getattr(node[0], 'sig', 'unknown')
            
            if actual_type != expected_type:
                print(f"error: returned value has the wrong type at or near line {node.lineno}", file=sys.stderr)
                sys.exit(1)

    def n_breakStmt(self, node):
        # start looking up the tree 
        current = getattr(node, 'parent', None)
        
        # keep climbing until we hit the top of the tree 
        while current is not None:
            if current.type == 'whileStmt':
                return # while loop exists so break is fine here
                
            if current.type in ['funcDecl', 'maindecl']:
                break # hit the end without seeing while loop
                
            current = getattr(current, 'parent', None)

        # illegal break
        print(f"error: break must be inside 'while' at or near line {node.lineno}", file=sys.stderr)
        sys.exit(1)