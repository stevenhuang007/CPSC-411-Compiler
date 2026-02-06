lexer grammar Lexer;

// reserved keywords
IF:         'if';
ELSE:       'else';
WHILE:      'while';
BREAK:      'break';
RETURN:     'return';
TRUE:       'true';
FALSE:      'false';
INT:        'int'; 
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
NUMBER: [0-9]+ ;

// string literals
STRING_LITERAL: '"' ( ~["\\\r\n] | ESCAPE )* '"' ;
// need to handle errors for unfinished strings and newlines in strings
UNFINISHED_STRING: '"' ( ~["\\\r\n] | ESCAPE )* {
    import util;
    util.error("EOF in string", self.line);
} ;
// self.line - 1 because the newline is on the next line - want error on the line where it starts
NEWLINE_IN_STRING: '"' ( ~[\\\r\n"] | ESCAPE )* '\n' {
    import util
    util.error("NL in string", self.line - 1) 
};

fragment ESCAPE: '\\' [bfnrt"'\\]; // fragment for escape sequences

// comments
COMMENT: '//' ~[\r\n]* -> skip ;

// whitespace
WHITESPACE: [ \n\t\r\f]+ -> skip;

DEFAULT: . {
    import util;
    util.warning('unknown char', self.line);
    self.skip();
};