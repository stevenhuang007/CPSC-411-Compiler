lexer grammar Lexer;

// reserved keywords
IF:         'if';
ELSE:       'else';
WHILE:      'while';
BREAK:      'break';
RETURN:     'return';
TRUE:       'true';
FALSE:      'false';
TYPE_INT:   'int'; 
VOID:       'void';
BOOLEAN:    'boolean';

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
INT_LITERAL: '0' | [1-9] [0-9]* ;

// string literals
// Only the character escapes \b, \f, \t, \r, \n, \', \", \\ need to be supported.
STRING_LITERAL: '"' ( ~["\\] | '\\' [bfnrt"'\\] )* '"' ;
// match anything within a string, if its not a quote or backslash, accept, if it is then move to the right and check

// comments
COMMENT: '//' ~[\n\r]* -> skip ;

// whitespace
WHITESPACE: [ \n\t\r\f]+ -> skip;