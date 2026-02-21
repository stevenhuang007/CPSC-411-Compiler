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
# import cpsc411  // forgot how this import went

# class to handle warnings
class MyWarningListener(ErrorListener):
    def syntaxError(self, recognizer, offendingSymbol, line, col, msg, e):
        util.warning('unknown char', line)

if __name__ == '__main__':
    # check command line args
    if len(sys.argv) != 2:
        print(f'usage: python3 {sys.argv[0]} file', file=sys.stderr)
        sys.exit(1)
    
    filename = sys.argv[1] # get filename from command line
    
    # create input stream from file
    fstream = antlr4.FileStream(filename, encoding='latin-1')

    # give input stream to a new scanner instance
    scanner = Lexer(fstream)

    # remove any existing error listeners and add ours
    scanner.removeErrorListeners()
    scanner.addErrorListener(MyWarningListener())

    # print tokens, calling scanner directly
    while (t := scanner.nextToken()):
        # stop at EOF
        if t.type == t.EOF:
            print(f"<EOF> @ line {t.line}, attr '<EOF>'")
            break

        util.reset_warnings() # reset warnings for each token
        token_name = scanner.symbolicNames[t.type]
        sanitized_text = util.sanitize(t.text) 
        
        print(f"{token_name} @ line {t.line}, attr '{sanitized_text}'") 
    
    # tstream = antlr4.CommonTokenStream(scanner) # create token stream from scanner
    # parser = Parser(tstream) # create parser instance
    # parser.removeErrorListeners() # remove default error listeners
    # parser.addErrorListener(MyWarningListener()) # add our warning listener

    # cst = parser.start() # start parsing and get the CST

    # ast = shaper.shapetree(cst) # shape the CST into an AST
    # print(ast)

    # AST can be rendered in an X11 window
    # view = cpsc411.ASTView(ast)
    # view.png('ast.png') # save AST as PNG

