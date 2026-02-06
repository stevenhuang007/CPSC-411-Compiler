ANTLR = ~aycock/411/bin/cpsc411-antlr4
all: Lexer.py

Lexer.py: Lexer.g4 
	$(ANTLR) Lexer.g4

.PHONY: clean # without .phony, make would create a file named clean
clean:
	$(RM) Lexer.py Lexer.tokens Lexer.interp  
	$(RM) -R __pycache__