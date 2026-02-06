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
STRING: '"' ( ~["\\\r\n] | ESCAPE )* '"' ;

// bad escape sequences 
BAD_ESCAPE: '"' ( ~[\\\r\n"] | ESCAPE )* '\\' . {
    import util
    util.error("bad escape in string", self.line) 
};

// handle newlines in strings, report error on the line where the string starts, not the next line
NEWLINE_IN_STRING: '"' ( ~[\\\r\n"] | ESCAPE )* '\n' {
    import util
    util.error("NL in string", self.line - 1) 
};

// handle carriage returns in strings
CARRIAGE_RETURN_IN_STRING: '"' ( ~[\\\r\n"] | ESCAPE )* '\r' {
    import util
    util.error("CR in string", self.line) 
};

// handle EOF in string
UNFINISHED_STRING: '"' ( ~["\\\r\n] | ESCAPE )* {
    import util;
    util.error("EOF in string", self.line);
} ;

fragment ESCAPE: '\\' [bfnrt"'\\]; // fragment for escape sequences

// comments
COMMENT: '//' ~[\r\n]* -> skip ;

// whitespace
WHITESPACE: [ \n\t\r\f]+ -> skip;

// catch-all for unknown characters
DEFAULT: . {
    import util;
    util.warning('unknown char', self.line);
    self.skip();
};