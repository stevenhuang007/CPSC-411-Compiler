lexer grammar Lexer;

// reserved keywords
IF:     'if';
ELSE:   'else';
WHILE:  'while';
BREAK:  'break';
RETURN: 'return';
TRUE:   'true';
FALSE:  'false';
TYPE_INT:    'int'; 
VOID:   'void';
BOOLEAN: 'boolean';

// operators
PLUS:       '+';
MINUS:      '-';
TIMES:      '*';
DIVIDE:     '/';
MOD:        '%';
LT:         '<';
LEQ:        '<=';
GT:         '>';
GEQ:        '>=';
ASSIGN:     '=';
EQ:         '==';
NEQ:        '!=';
NOT:        '!';
AND:        '&&';
OR:         '||';
LPAREN:     '(';
RPAREN:     ')';
LBRACE:     '{';
RBRACE:     '}';
SEMI:       ';';
COMMA:      ',';

// Identifiers. Must start with an alphabetic character (or underscore); may be followed by any number of alphanumeric characters (or underscores)
ID: [a-zA-Z_] [a-zA-Z0-9_]* ;

// integer literals

// string literals

// comments

// whitespace
WHITESPACE: [ \n\t\r\f]+ -> skip;