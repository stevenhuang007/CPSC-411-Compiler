# symbol table and semantic logic file
import sys
import util
import cpsc411

class LabelTraversal(cpsc411.ASTTraversal): # assigns a unique number to every AST node for display
    def __init__(self, ast):
        self.n = 1
        super().__init__(ast)
    
    def default(self, node):
        node.num = self.n
        self.n += 1

class Symbol: # wraps a symbol table entry dict, giving each symbol a name like sym1, sym2, etc
    _counter = 0
    
    def __init__(self, attributes):
        Symbol._counter += 1
        self.num = Symbol._counter
        self._attrs = attributes  
    
    def __getitem__(self, key):
        return self._attrs[key]  
    
    def __contains__(self, key):
        return key in self._attrs
    
    def get(self, key, default=None):
        return self._attrs.get(key, default)
    
class LabelView(cpsc411.ASTView):
    def v_num(self, attr):
        return None

    def v_parent(self, attr):
        return None

    def v_sym(self, attr): # display symbol as something like sym=sym1
        return f'sym=sym{attr.num}'

    def v_sig(self, attr): # type signature
        return f"sig='{attr}'"

    def v_lineno(self, attr): 
        return f'lineno={attr}'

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
        # defines a new symbol in the current scope, false if its already defined
        top_scope = self.scopes[-1]
        if name in top_scope:
            return False
        top_scope[name] = Symbol(attributes)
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
        self.define("printb",  {'kind': 'func', 'params': ['bool'], 'return': 'void'})
        self.define("printc",  {'kind': 'func', 'params': ['int'],     'return': 'void'})
        self.define("printi",  {'kind': 'func', 'params': ['int'],     'return': 'void'})
        self.define("prints",  {'kind': 'func', 'params': ['string'],  'return': 'void'})

class ParentTraversal(cpsc411.ASTTraversal):
    # stitches parent pointers into every AST node for upward tree traversal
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
            if var_type == 'boolean': var_type = 'bool'
            var_name = node[1].attr
            
            # try to keep track of the variable in the symbol table
            success = self.symtab.define(var_name, {'kind': 'var', 'type': var_type})
            if not success:
                util.error(f"'{var_name}' redefined", node.lineno)

    def n_maindecl(self, node):
        # catches the main function and checks for duplicates
        self.main_count += 1
        if self.main_count > 1:
            util.error("multiple main declarations found", node.lineno)

        # get the actual name of the main function 
        main_declarator = node[0]
        func_name = main_declarator[0].attr
        
        # save the name 
        self.symtab.main_func_name = func_name

        # check if main has parameters
        if len(main_declarator) > 1:
            util.error("main declaration can't have parameters", node.lineno)
        
        # define main in the global symbol table 
        success = self.symtab.define(func_name, {'kind': 'func', 'params': [], 'return': 'void'})
        if not success:
            util.error(f"'{func_name}' redefined", node.lineno) 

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
            util.error(f"'{func_name}' redefined", node.lineno)

class Pass2(cpsc411.ASTTraversal):
    def __init__(self, ast, symtab):
        super().__init__(ast)
        self.symtab = symtab

    def n_funcDecl(self, node):
        self.symtab.open_scope()
        func_declarator = node[0][1]
        if len(func_declarator) > 1:
            for formal in func_declarator[1]:
                param_type = formal[0].attr
                if param_type == 'boolean': param_type = 'bool'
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
                util.error(f"local declaration not in outermost block", node.lineno)

            # if it passed the check, define it in the current scope
            node.type = 'varDecl'
            var_type = node[0].attr
            var_type = node[0].attr
            if var_type == 'boolean': var_type = 'bool'
            node.sig = var_type
            var_name = node[1].attr
            success = self.symtab.define(var_name, {'kind': 'var', 'type': var_type})
            if not success:
                util.error(f"'{var_name}' redefined", node.lineno)
        except AttributeError:
            pass 

    def n_block(self, node):
        # only open a new scope if it's a nested block
        if getattr(node, 'parent', None) and node.parent.type not in ['funcDecl', 'maindecl']:
            self.symtab.open_scope()
        
    def n_block_exit(self, node):
        if getattr(node, 'parent', None) and node.parent.type not in ['funcDecl', 'maindecl']:
            self.symtab.close_scope()

    def n_ID(self, node):
        node.sym = self.symtab.lookup(node.attr)

class Pass3(cpsc411.ASTTraversal):
    def __init__(self, ast, symtab):
        super().__init__(ast)
        self.symtab = symtab

        # setup the valid type combinations 
        self.type_table = {
            # binary operators
            'ADD': { ('int', 'int'): 'int' },
            'SUB': { ('int', 'int'): 'int' },
            'MUL': { ('int', 'int'): 'int' },
            'DIV': { ('int', 'int'): 'int' },

            # relations
            'EQ':  { ('int', 'int'): 'bool', ('bool', 'bool'): 'bool' },
            'NEQ':  { ('int', 'int'): 'bool', ('bool', 'bool'): 'bool' },
            'LT':  { ('int', 'int'): 'bool' },
            'GT':  { ('int', 'int'): 'bool' },
            'LE':  { ('int', 'int'): 'bool' },
            'GE':  { ('int', 'int'): 'bool' },

            # logical
            'AND': { ('bool', 'bool'): 'bool' },
            'OR':  { ('bool', 'bool'): 'bool' },

            # unary operators
            'UMINUS': { ('int',): 'int' },
            'NOT':    { ('bool',): 'bool' }
        }

    def n_ID(self, node):
        # grab the symbol that pass 2 glued to this node
        sym = getattr(node, 'sym', None)
        
        # if the id is not in the table, its undeclared
        if not sym:
            util.error(f"unknown identifier '{node.attr}'", node.lineno)
            
        # variables just get their type
        if sym['kind'] == 'var':
            node.sig = sym['type'] 
        # a function with no params becomes 'f()'
        elif sym['kind'] == 'func':
            params = ','.join(sym['params'])
            node.sig = f"f({params})"

    def n_NUMBER(self, node): 
        # test 26: out of range -> 2^31 - 1 (2147483647)
        val = int(node.attr)
        # absolute maximum limit
        if val > 2147483648:
            util.error("number out of range", node.lineno)
            
        # test 27: 2147483648 is a special edge case -> valid if it is negative
        if val == 2147483648:
            # climb up the tree to see if it's attached to a unary minus
            curr = getattr(node, 'parent', None)
            is_valid = False
            
            while curr:
                if curr.type == 'UMINUS':
                    is_valid = True
                    break
                # stop looking if we hit a major boundary
                if curr.type in ['ASSIGN', 'exprStmt', 'funcCall', 'ADD', 'SUB', 'MUL', 'DIV']: 
                    break 
                curr = getattr(curr, 'parent', None)
                
            if not is_valid:
                util.error("number out of range", node.lineno)
                
        node.sig = 'int'
        
    def n_TRUE(self, node):   
        node.sig = 'bool'
        
    def n_FALSE(self, node):  
        node.sig = 'bool'

    def n_funcCall(self, node):
        # checks function calls for correct number and types of arguments
        func_name = node[0].attr

        # get the actual name of the main function from the symbol table
        main_name = getattr(self.symtab, 'main_func_name', 'main')
        
        # cannot call main explicitly 
        if func_name == 'main':
            util.error("can't call the main function", node.lineno)
        
        # grab the symbol pass 2 glued to the id node
        func_info = getattr(node[0], 'sym', None)
        
        # if the function doesn't exist, that's a different error 
        if not func_info or func_info['kind'] != 'func':
            node.sig = 'unknown'
            return
            
        # set the return type of this function call for the tree
        node.sig = func_info['return']
        
        # get the expected parameter types from the symbol table
        expected_params = func_info['params']
        
        # get the actual parameter nodes provided in the call
        actual_args = node[1] if len(node) > 1 else []
        
        # number of arguments doesn't match
        if len(expected_params) != len(actual_args):
            util.error("number/type of arguments doesn't match function declaration", node.lineno)

        # check that each argument matches the expected type
        for i in range(len(expected_params)):
            expected_type = expected_params[i]
            actual_type = getattr(actual_args[i], 'sig', 'unknown')
            if expected_type != actual_type:
                util.error("number/type of arguments doesn't match function declaration", node.lineno)

    def n_ASSIGN(self, node):
        # child 0 is the variable, child 1 is the value
        left_type = getattr(node[0], 'sig', 'unknown')
        right_type = getattr(node[1], 'sig', 'unknown')

        # types must match exactly for assignment
        if left_type != right_type:
            util.error("type mismatch in assignment", node.lineno)
        
        # the result of an assignment expression is the type of the value
        node.sig = left_type
    
    def default(self, node):
        # catches weirdly parsed boolean literal types
        node_type = getattr(node, 'type', '')
        
        if node_type in ["'true'"]:
            node.sig = 'bool'
        elif node_type in ["'false'"]:
            node.sig = 'bool'

    def _check_table_op(self, node, op_name, op_symbol):
        # grab the types coming up from the bottom of the tree
        child_types = tuple(getattr(child, 'sig', 'unknown') for child in node)
        
        # look up that specific tuple in the table
        result_type = self.type_table.get(op_name, {}).get(child_types)
        
        if not result_type:
            util.error(f"type mismatch for '{op_symbol}'", node.lineno)
            
        # pass the resultant type up the tree
        node.sig = result_type

    # operations using the type table
    def n_ADD(self, node): self._check_table_op(node, 'ADD', '+')
    def n_SUB(self, node): self._check_table_op(node, 'SUB', '-')
    def n_MUL(self, node): self._check_table_op(node, 'MUL', '*')
    def n_DIV(self, node): self._check_table_op(node, 'DIV', '/')
    def n_UMINUS(self, node): self._check_table_op(node, 'UMINUS', '-')
    def n_EQ(self, node):  self._check_table_op(node, 'EQ', '==')
    def n_NEQ(self, node):  self._check_table_op(node, 'NEQ', '!=')
    def n_LT(self, node):  self._check_table_op(node, 'LT', '<')
    def n_GT(self, node):  self._check_table_op(node, 'GT', '>')
    def n_LE(self, node):  self._check_table_op(node, 'LE', '<=')
    def n_GE(self, node):  self._check_table_op(node, 'GE', '>=')
    def n_AND(self, node): self._check_table_op(node, 'AND', '&&')
    def n_OR(self, node):  self._check_table_op(node, 'OR', '||')
    def n_NOT(self, node): self._check_table_op(node, 'NOT', '!')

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
                util.error(f"no return statement in non-void function '{func_name}'", node.lineno)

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
            util.error(f"this function can't return a value at or near line", node.lineno)
        
        # non-void functions must return values
        if expected_type != 'void' and not has_return_value:
            util.error(f"this function must return a value", node.lineno)

        # returned value must match the function's expected return type
        if expected_type != 'void' and has_return_value:
            # Grab the signature that Pass3 attached to the child node
            actual_type = getattr(node[0], 'sig', 'unknown')
            
            if actual_type != expected_type:
                util.error(f"returned value has the wrong type", node.lineno)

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
        util.error(f"break must be inside 'while'", node.lineno)

    def n_exprStmt(self, node):
        # grab the expression inside the statement
        child = node[0]
        
        # valid expression statements must be function calls or assignments
        valid_types = ['funcCall', 'ASSIGN']
        
        if child.type not in valid_types:
            util.error(f"must be assignment or function call", node.lineno)

    def _check_boolean_condition(self, node):
        # the condition expression is always the first child
        cond_type = getattr(node[0], 'sig', 'unknown')
        
        if cond_type != 'bool':
            util.error(f"need a boolean expression", node.lineno)
  
    def n_whileStmt(self, node):
        self._check_boolean_condition(node) # checks while

    def n_ifStmt(self, node):
        self._check_boolean_condition(node) # checks if

    def n_ifElseStmt(self, node):
        self._check_boolean_condition(node) # checks if/else