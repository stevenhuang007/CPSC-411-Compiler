import sys
import util
import cpsc411

class CodeGen(cpsc411.ASTTraversal):
    def __init__(self, ast, symtab):
        super().__init__(ast)
        self.symtab = symtab
        
        # .data holds our variables and static strings
        self.data_asm = [
            ".data",
            'str_true: .asciiz "true"',
            'str_false: .asciiz "false"'
        ] 
        
        # .text holds the actual executable instructions
        self.text_asm = [".text", "    .globl main"] 
        
        self.label_counter = 0 
        self.string_counter = 0
        self.loop_end_labels = [] # stack to track where 'break' should jump to
        
        self.free_regs = ['$s0', '$s1', '$s2', '$s3', '$s4', '$s5', '$s6', '$s7']

    # utility & helper methods
    def generate(self):
        # use preorder so we can intercept nodes going down and coming back up
        self.preorder()
        
        # tack on the built-in mips functions at the very bottom
        self.emit_builtins()
        
        # join all the lists into string blocks with newlines and print
        print('\n'.join(self.data_asm))
        print('\n'.join(self.text_asm))

    def allocate_reg(self):
        # grab a register from the pool
        if len(self.free_regs) == 0:
            print("error: out of registers! expression too complex.", file=sys.stderr)
            sys.exit(1)
        return self.free_regs.pop(0)

    def free_reg(self, reg):
        # throw the register back in the pool so we can reuse it
        self.free_regs.append(reg) 

    def emit(self, instruction):
        # helper to keep our mips instructions indented and clean
        self.text_asm.append(f"    {instruction}")

    def emit_label(self, label):
        # helper to format labels flush left with a colon
        self.text_asm.append(f"{label}:")

    def _get_locals(self, node):
        # recursively hunt down every local variable and param in a function 
        # so we know what to back up for recursion
        locals_list = []
        def visit(n):
            if not hasattr(n, 'type'): return
            if n.type in ['varDecl', 'formal']:
                locals_list.append(n[1].attr)
            for child in n:
                visit(child)
        visit(node)
        return locals_list

    # variables & memory
    def n_globVarDecl(self, node):
        var_name = node[1].attr
        # reserve 4 bytes in memory, starting at 0
        decl = f"V_{var_name}: .word 0"
        if decl not in self.data_asm:
            self.data_asm.append(decl)
        self.prune()

    def n_varDecl(self, node):
        # treating locals like globals for simplicity
        var_name = node[1].attr
        decl = f"V_{var_name}: .word 0"
        if decl not in self.data_asm:
            self.data_asm.append(decl)
        self.prune()

    def n_formal(self, node):
        # function params get tossed in global memory too
        var_name = node[1].attr
        decl = f"V_{var_name}: .word 0"
        if decl not in self.data_asm:
            self.data_asm.append(decl)
        self.prune()

    def n_ASSIGN(self, node):
        # manually evaluate the right side first
        self.preorder(node[1])
        val_reg = node[1].reg
        var_name = node[0].attr

        self.emit(f"sw {val_reg}, V_{var_name}")
        
        # pass the value up for chained assignments 
        node.reg = val_reg
        self.prune() # prune so we don't double-evaluate

    def n_ID_exit(self, node):
        # ignore if this is jus a function name being called
        if hasattr(node, 'sym') and node.sym and node.sym['kind'] == 'func':
            return
            
        # otherwise, this is a variable being read
        var_name = node.attr
        reg = self.allocate_reg()
        
        # use spim pseudo-instruction to load directly from the label
        self.emit(f"lw {reg}, V_{var_name}")

        node.reg = reg

    # functions & program structure
    def n_maindecl(self, node):
        self.emit_label("main")
        
    def n_maindecl_exit(self, node):
        # jump to the halt routine when main is done so we exit clean
        self.emit("j Lhalt")

    def n_funcDecl(self, node):
        func_name = node[0][1][0].attr
        self.emit_label(f"F_{func_name}")
        
        # recursion protection prologue
        locals_list = self._get_locals(node)
        node.locals_list = locals_list # save this for the exit hook
        
        s_regs = ['$s0', '$s1', '$s2', '$s3', '$s4', '$s5', '$s6', '$s7']
        stack_size = 4 + (4 * len(locals_list)) + (4 * len(s_regs))
        node.stack_size = stack_size  # save for exit hook
            
        # move stack pointer down to carve out memory
        self.emit(f"subu $sp, $sp, {stack_size}")
        self.emit(f"sw $ra, {stack_size - 4}($sp)") # save return address

        # save $s registers at the top of the frame
        s_base = stack_size - 4 - (4 * len(s_regs))
        for i, reg in enumerate(s_regs):
            self.emit(f"sw {reg}, {s_base + i * 4}($sp)")
        
        # save old global values to the stack so recursion doesn't nuke them
        for i, var_name in enumerate(locals_list):
            val_reg = self.allocate_reg()
            self.emit(f"lw {val_reg}, V_{var_name}")
            self.emit(f"sw {val_reg}, {i * 4}($sp)")
            self.free_reg(val_reg)

        # move the incoming arguments from $a0-$a3 into memory
        func_declarator = node[0][1]
        if len(func_declarator) > 1:
            formals = func_declarator[1]

            # test 20 - John gave us a free pass on this one since MIPS only has 4 arg registers (too complex to handle more than 4 params)
            if len(formals) > 4:
                print("error: out of call registers (MIPS limited to 4 params)", file=sys.stderr)
                sys.exit(1)

            arg_regs = ['$a0', '$a1', '$a2', '$a3']
            for i, formal_node in enumerate(formals):
                param_name = formal_node[1].attr
                self.emit(f"sw {arg_regs[i]}, V_{param_name}")
                
    def n_funcDecl_exit(self, node):
        func_name = node[0][1][0].attr
        ret_type = node[0][0].attr

        if ret_type != 'void':
            self.emit("j L_error_noret")
        
        self.emit_label(f"L_{func_name}_end")
        
        locals_list = node.locals_list
        stack_size = node.stack_size
        s_regs = ['$s0', '$s1', '$s2', '$s3', '$s4', '$s5', '$s6', '$s7']
        s_base = stack_size - 4 - (4 * len(s_regs))

        # restore global variables
        for i, var_name in enumerate(locals_list):
            val_reg = self.allocate_reg()
            self.emit(f"lw {val_reg}, {i * 4}($sp)")
            self.emit(f"sw {val_reg}, V_{var_name}")
            self.free_reg(val_reg)

        # restore $s registers
        s_regs = ['$s0', '$s1', '$s2', '$s3', '$s4', '$s5', '$s6', '$s7']
        s_base = stack_size - 4 - (4 * len(s_regs))
        for i, reg in enumerate(s_regs):
            self.emit(f"lw {reg}, {s_base + i * 4}($sp)")

        self.emit(f"lw $ra, {stack_size - 4}($sp)")
        self.emit(f"addu $sp, $sp, {stack_size}")
        self.emit("jr $ra")

    def n_returnStmt_exit(self, node):
        # mips convention puts return values in $v0
        if len(node) > 0:
            val_reg = node[0].reg
            self.emit(f"move $v0, {val_reg}")
            self.free_reg(val_reg)
            
        # climb the ast to see what function we're currently inside
        curr = getattr(node, 'parent', None)
        while curr is not None and curr.type not in ['funcDecl', 'maindecl']:
            curr = getattr(curr, 'parent', None)
            
        # jump to that specific function's cleanup epilogue
        if curr.type == 'funcDecl':
            func_name = curr[0][1][0].attr
            self.emit(f"j L_{func_name}_end")
        elif curr.type == 'maindecl':
            self.emit("j Lhalt")

    def n_funcCall_exit(self, node):
        func_name = node[0].attr
        
        if len(node) > 1:
            actuals = node[1]
            if len(actuals) > 4:
                print("error: out of call registers (MIPS limited to 4 args)", file=sys.stderr)
                sys.exit(1)
            arg_regs = ['$a0', '$a1', '$a2', '$a3']
            for i, arg_node in enumerate(actuals):
                self.emit(f"move {arg_regs[i]}, {arg_node.reg}")
                self.free_reg(arg_node.reg)

        builtins = ['printb', 'printc', 'printi', 'prints', 'getchar', 'halt']
        if func_name in builtins:
            self.emit(f"jal L{func_name}")
        else:
            self.emit(f"jal F_{func_name}")

        if getattr(node, 'sig', 'void') != 'void':
            res_reg = self.allocate_reg()
            self.emit(f"move {res_reg}, $v0")
            node.reg = res_reg

    def emit_builtins(self):
        self.emit_label("Lprints")
        self.emit("li $v0, 4")   
        self.emit("syscall")
        self.emit("jr $ra")

        self.emit_label("Lhalt")
        self.emit("li $v0, 10")  
        self.emit("syscall")

        self.emit_label("Lprinti")
        self.emit("li $v0, 1")   
        self.emit("syscall")
        self.emit("jr $ra")

        self.emit_label("Lprintb")
        # booleans are 1 or 0. if 0, branch down to the false block
        self.emit("beqz $a0, Lprintb_false") 
        self.emit("la $a0, str_true")
        self.emit("j Lprintb_print") # skip over the false block
        self.emit_label("Lprintb_false")
        self.emit("la $a0, str_false")
        self.emit_label("Lprintb_print")
        self.emit("li $v0, 4")
        self.emit("syscall")
        self.emit("jr $ra")

        self.emit_label("Lprintc")
        self.emit("li $v0, 11")  
        self.emit("syscall")
        self.emit("jr $ra")

        self.emit_label("Lgetchar")
        
        # add the buffer variables to the top of the .data segment
        if 'Lgetchar_buf: .space 256' not in self.data_asm:
            self.data_asm.append('Lgetchar_buf: .space 256')
            self.data_asm.append('Lgetchar_pos: .word 0')
            self.data_asm.append('Lgetchar_len: .word 0')

        self.emit("lw $t0, Lgetchar_pos")
        self.emit("lw $t1, Lgetchar_len")
        self.emit("blt $t0, $t1, Lgetchar_read") # if pos < len, we still have chars in the buffer

        # buffer is empty, so read a new line from the user/file
        self.emit("la $a0, Lgetchar_buf")
        self.emit("sb $zero, 0($a0)") # clear first byte to detect eof
        self.emit("li $v0, 8")        # syscall 8: read string
        self.emit("li $a1, 256")      # max length
        self.emit("syscall")

        # check if we hit eof 
        self.emit("lb $t2, 0($a0)")
        self.emit("beqz $t2, Lgetchar_eof")

        # manually calculate the length of the string spim just read
        self.emit("li $t1, 0")
        self.emit_label("Lgetchar_len_loop")
        self.emit("add $t3, $a0, $t1")
        self.emit("lb $t2, 0($t3)")
        self.emit("beqz $t2, Lgetchar_len_found")
        self.emit("addiu $t1, $t1, 1")
        self.emit("j Lgetchar_len_loop")

        # save the new length and reset position to 0
        self.emit_label("Lgetchar_len_found")
        self.emit("sw $t1, Lgetchar_len")
        self.emit("li $t0, 0")
        self.emit("sw $t0, Lgetchar_pos")

        # read the single character from the buffer and increment position
        self.emit_label("Lgetchar_read")
        self.emit("la $a0, Lgetchar_buf")
        self.emit("add $a0, $a0, $t0")
        self.emit("lb $v0, 0($a0)")
        self.emit("addiu $t0, $t0, 1")
        self.emit("sw $t0, Lgetchar_pos")
        self.emit("jr $ra")

        # if eof, return -1 
        self.emit_label("Lgetchar_eof")
        self.emit("li $v0, -1")
        self.emit("jr $ra")

        self.emit_label("L_error_div0")
        self.data_asm.append('msg_div0: .asciiz "runtime error: division by zero\\n"')
        self.emit("la $a0, msg_div0")
        self.emit("jal Lprints")
        self.emit("j Lhalt")

        self.emit_label("L_error_noret")
        self.data_asm.append('msg_noret: .asciiz "runtime error: reached end of non-void function without returning\\n"')
        self.emit("la $a0, msg_noret")
        self.emit("jal Lprints")
        self.emit("j Lhalt")

    # control flow
    def n_whileStmt(self, node):
        start_label = f"L_while_start_{self.label_counter}"
        end_label = f"L_while_end_{self.label_counter}"
        skip_label = f"L_skip_{self.label_counter}"
        self.label_counter += 1

        # track the end label so inner break statements know where to jump
        self.loop_end_labels.append(end_label)
        
        self.emit_label(start_label)
        
        # evaluate condition. branch if equal to zero jumps to the end
        self.preorder(node[0])
        cond_reg = node[0].reg
        
        # mips 16-bit branch overflow fix
        self.emit(f"bnez {cond_reg}, {skip_label}") # if true, skip the jump
        self.emit(f"j {end_label}")                 # if false
        self.emit_label(skip_label)
        
        self.free_reg(cond_reg)

        # evaluate body, then jump back up to the start
        self.preorder(node[1])
        self.emit(f"j {start_label}")
        
        self.emit_label(end_label)
        
        # loop is done, pop the break label and prune
        self.loop_end_labels.pop()
        self.prune()

    def n_ifStmt(self, node):
        end_label = f"L_if_end_{self.label_counter}"
        skip_label = f"L_skip_{self.label_counter}"
        self.label_counter += 1

        self.preorder(node[0])
        cond_reg = node[0].reg
        
        # mips 16-bit branch overflow fix
        self.emit(f"bnez {cond_reg}, {skip_label}")
        self.emit(f"j {end_label}")
        self.emit_label(skip_label)
        
        self.free_reg(cond_reg)

        # evaluate body
        self.preorder(node[1])
        
        self.emit_label(end_label)
        self.prune()

    def n_ifElseStmt(self, node):
        else_label = f"L_else_{self.label_counter}"
        end_label = f"L_if_end_{self.label_counter}"
        skip_label = f"L_skip_{self.label_counter}"
        self.label_counter += 1

        self.preorder(node[0])
        cond_reg = node[0].reg
        
        # mips 16-bit branch overflow fix
        self.emit(f"bnez {cond_reg}, {skip_label}")
        self.emit(f"j {else_label}")
        self.emit_label(skip_label)
        
        self.free_reg(cond_reg)

        # evaluate if body
        self.preorder(node[1])
        # skip over the else block when the if body is done
        self.emit(f"j {end_label}")
        
        # evaluate else body
        self.emit_label(else_label)
        self.preorder(node[2])
        
        self.emit_label(end_label)
        self.prune()

    def n_breakStmt(self, node):
        # grab the most recent loop's end label and jump to it
        end_label = self.loop_end_labels[-1]
        self.emit(f"j {end_label}")

    def n_AND(self, node):
        end_label = f"L_and_end_{self.label_counter}"
        skip_label = f"L_skip_{self.label_counter}"
        self.label_counter += 1

        # evaluate the left side first
        self.preorder(node[0])
        left_reg = node[0].reg

        # mips 16-bit branch overflow fix
        self.emit(f"bnez {left_reg}, {skip_label}")
        self.emit(f"j {end_label}")
        self.emit_label(skip_label)

        # if we didn't jump, left is true so evaluate the right side
        self.preorder(node[1])
        right_reg = node[1].reg

        # the final answer is whatever the right side is
        self.emit(f"move {left_reg}, {right_reg}")
        self.free_reg(right_reg)

        self.emit_label(end_label)
        node.reg = left_reg
        self.prune() 

    def n_OR(self, node):
        end_label = f"L_or_end_{self.label_counter}"
        skip_label = f"L_skip_{self.label_counter}"
        self.label_counter += 1

        # evaluate the left side first
        self.preorder(node[0])
        left_reg = node[0].reg

        self.emit(f"beqz {left_reg}, {skip_label}")
        self.emit(f"j {end_label}")
        self.emit_label(skip_label)

        # if we didn't jump, left is false so evaluate the right side
        self.preorder(node[1])
        right_reg = node[1].reg

        # the final answer is whatever the right side is
        self.emit(f"move {left_reg}, {right_reg}")
        self.free_reg(right_reg)

        self.emit_label(end_label)
        node.reg = left_reg
        self.prune() 

    # literals
    def n_NUMBER_exit(self, node):
        reg = self.allocate_reg()
        val = node.attr
        # load immediate puts a raw number directly into a register
        self.emit(f"li {reg}, {val}")
        node.reg = reg 

    def n_STRING_exit(self, node):
        label = f"str_{self.string_counter}"
        self.string_counter += 1
        
        # strip the outer quotes off the string so we can manipulate the inside
        raw_str = node.attr[1:-1]
        
        # swap literal two-character escape sequences 
        raw_str = raw_str.replace('\\b', '\\010')  # backspace 
        raw_str = raw_str.replace('\\f', '\\014')  # form feed 
        raw_str = raw_str.replace('\\r', '\\015')  # carriage return 
        raw_str = raw_str.replace('\\\\', '\\\\')
        
        raw_str = raw_str.replace('\\t', '\\t')    
        raw_str = raw_str.replace('\\n', '\\n')    
        raw_str = raw_str.replace("\\'", "'")      
        raw_str = raw_str.replace('\\"', '\\"')
        
        # put the quotes back on and write to memory
        clean_str = f'"{raw_str}"'
        self.data_asm.append(f"{label}: .asciiz {clean_str}")
        
        # pass the memory address of the string up the tree
        reg = self.allocate_reg()
        self.emit(f"la {reg}, {label}")
        node.reg = reg

    def n_TRUE_exit(self, node):
        reg = self.allocate_reg()
        self.emit(f"li {reg}, 1")
        node.reg = reg
        
    def n_FALSE_exit(self, node):
        reg = self.allocate_reg()
        self.emit(f"li {reg}, 0")
        node.reg = reg

    # math & logic operators
    def n_ADD_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        self.emit(f"addu {left}, {left}, {right}")
        self.free_reg(right) # right side consumed, throw back to pool
        node.reg = left      # pass left side up holding the new answer

    def n_SUB_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        self.emit(f"subu {left}, {left}, {right}")
        self.free_reg(right)
        node.reg = left

    def n_UMINUS_exit(self, node):
        reg = node[0].reg
        # neg negates a single register (like 5 to -5)
        self.emit(f"subu {reg}, $zero, {reg}")
        node.reg = reg

    def n_AND_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        # bitwise and for booleans 
        self.emit(f"and {left}, {left}, {right}")
        self.free_reg(right)
        node.reg = left

    def n_OR_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        # bitwise or for booleans 
        self.emit(f"or {left}, {left}, {right}")
        self.free_reg(right)
        node.reg = left
    
    def n_EQ_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        # seq sets left to 1 if left == right, else 0
        self.emit(f"seq {left}, {left}, {right}")
        self.free_reg(right)
        node.reg = left

    def n_GE_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        # sge sets left to 1 if left >= right, else 0
        self.emit(f"sge {left}, {left}, {right}")
        self.free_reg(right)
        node.reg = left

    def n_LE_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        # sle sets left to 1 if left <= right, else 0
        self.emit(f"sle {left}, {left}, {right}")
        self.free_reg(right)
        node.reg = left

    def n_LT_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        # slt sets left to 1 if left < right, else 0
        self.emit(f"slt {left}, {left}, {right}")
        self.free_reg(right)
        node.reg = left

    def n_exprStmt_exit(self, node):
        child = node[0]
        if hasattr(child, 'reg') and child.reg:
            self.free_reg(child.reg)
    
    def n_NEQ_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        # sne sets left to 1 if left != right, else 0
        self.emit(f"sne {left}, {left}, {right}")
        self.free_reg(right)
        node.reg = left

    def n_GT_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        # sgt sets left to 1 if left > right, else 0
        self.emit(f"sgt {left}, {left}, {right}")
        self.free_reg(right)
        node.reg = left

    def n_DIV_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        
        ok_label = f"L_div_ok_{self.label_counter}"
        end_label = f"L_div_end_{self.label_counter}"
        self.label_counter += 1

        # division by zero
        self.emit(f"beqz {right}, L_error_div0")

        # minint / -1 overflows in 2's complement because it tries to flip the sign but there's no positive counterpart 
        temp = self.allocate_reg()
        self.emit(f"li {temp}, -1")
        self.emit(f"bne {right}, {temp}, {ok_label}") 
        self.emit(f"lui {temp}, 0x8000")
        self.emit(f"bne {left}, {temp}, {ok_label}") 
        self.emit(f"j {end_label}") 
        
        self.emit_label(ok_label)
        self.emit(f"div {left}, {right}")
        self.emit(f"mflo {left}")
        self.emit_label(end_label)
        
        self.free_reg(temp)
        self.free_reg(right)
        node.reg = left

    def n_MOD_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        
        # div calculates both quotient and remainder quietly
        self.emit(f"div {left}, {right}")
        
        # mfhi grabs the remainder out of the secret hi register
        self.emit(f"mfhi {left}")
        
        self.free_reg(right)
        node.reg = left

    def n_MUL_exit(self, node):
        left = node[0].reg
        right = node[1].reg
        # mips 'mul' handles the math and puts it right into the left register
        self.emit(f"mul {left}, {left}, {right}")
        self.free_reg(right)
        node.reg = left

    def n_NOT_exit(self, node):
        reg = node[0].reg
        # seq against $zero perfectly flips 1 to 0, and 0 to 1
        self.emit(f"seq {reg}, {reg}, $zero")
        node.reg = reg