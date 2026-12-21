# Canonical C++ subset for ranking complete source files.
#
# The fixed preamble declares every usable name. Short statements and
# control flow get low weights so they appear at practical ranks.
# Blocks are nonempty, literals are bounded, and vector operations avoid
# indexing. Generated programs can still loop or overflow at runtime.
# Preserve production order, spacing, and weights for each pinned version.

%weight tokens

program : "#include <iostream>\n#include <string>\n#include <vector>\nint a = 0, b = 0, c = 0, i = 0, j = 0, n = 0, x = 0, p = 0, sum = 0, idx = 0, tmp = 0, acc = 0, count = 0, total = 0, value = 0, result = 0, counter = 0, balance = 0;\ndouble ratio = 0.0, delta = 0.0, avg = 0.0;\nstd::string msg = \"\", name = \"\", line = \"\";\nstd::vector<int> data, items;\nint f(int p) { return p * p; }\nint clamp(int v) { return v < 0 ? 0 : v; }\nint max2(int a, int b) { return a > b ? a : b; }\nint main() {\n" stmts0 "  return " expr ";\n}\n"

# Statement lists
stmts0 :
       | stmt0 "\n" stmts0

body1 : stmt1 "\n"
      | stmt1 "\n" body1

body2 : stmt2 "\n"
      | stmt2 "\n" body2

# Statements, level 0 (indent "  ")
stmt0 : "  " var " = " expr ";"
      | "  " var " += " expr ";"
      | "  " var " -= " expr ";"
      | "  " var " *= " expr ";"
      | "  " var "++;"
      | "  " dvar " = " dexpr ";"
      | "  " dvar " += " dexpr ";"
      | "  " svar " = " sexpr ";"
      | "  " svar " += " sexpr ";"
      | "  " vvar ".push_back(" expr ");"
      | "  " vvar ".clear();"
      | "  std::cout << (" expr ") << std::endl;"
      | "  std::cout << (" sexpr ") << std::endl;"
      | "  if (" cond ") {\n" body1 "  }"
      | "  if (" cond ") {\n" body1 "  } else {\n" body1 "  }"
      | "  for (i = 0; i < " num "; i++) {\n" body1 "  }"
      | "  for (j = 0; j < " num "; j++) {\n" body1 "  }"
      | "  while (" cond ") {\n" body1 "  }"

# Statements, level 1 (indent "    ")
stmt1 : "    " var " = " expr ";"
      | "    " var " += " expr ";"
      | "    " var " -= " expr ";"
      | "    " var " *= " expr ";"
      | "    " var "++;"
      | "    " dvar " = " dexpr ";"
      | "    " dvar " += " dexpr ";"
      | "    " svar " = " sexpr ";"
      | "    " svar " += " sexpr ";"
      | "    " vvar ".push_back(" expr ");"
      | "    " vvar ".clear();"
      | "    std::cout << (" expr ") << std::endl;"
      | "    std::cout << (" sexpr ") << std::endl;"
      | "    if (" cond ") {\n" body2 "    }"
      | "    if (" cond ") {\n" body2 "    } else {\n" body2 "    }"
      | "    for (i = 0; i < " num "; i++) {\n" body2 "    }"
      | "    for (j = 0; j < " num "; j++) {\n" body2 "    }"
      | "    while (" cond ") {\n" body2 "    }"

# Statements, level 2 (indent "      "), leaves only
stmt2 : "      " var " = " expr ";"
      | "      " var " += " expr ";"
      | "      " var "++;"
      | "      " dvar " = " dexpr ";"
      | "      " svar " += " sexpr ";"
      | "      " vvar ".push_back(" expr ");"
      | "      std::cout << (" expr ") << std::endl;"
      | "      std::cout << (" sexpr ") << std::endl;"

# Boolean conditions
cond : bcmp
     | bcmp " && "@4 cond
     | bcmp " || "@4 cond

bcmp : expr relop expr
     | vvar ".empty()"
     | "!("@2 cond ")"@1
     | "("@2 cond ")"@1

relop : " < "@1 | " > "@1 | " == "@1 | " != "@1 | " <= "@1 | " >= "@1

# Integer expressions
expr : term
     | term " + "@6 expr
     | term " - "@6 expr

term : factor
     | factor " * "@6 term

factor : num
       | var
       | "f("@2 expr ")"@1
       | "clamp("@2 expr ")"@1
       | "max2("@2 expr ", " expr ")"@1
       | "(int)"@2 vvar ".size()"
       | "("@2 expr ")"@1
       | "("@2 cond " ? "@3 expr " : "@3 expr ")"@1

var : "a" | "b" | "c" | "i" | "j" | "n" | "x" | "p"
    | "sum" | "idx" | "tmp" | "acc"
    | "count" | "total" | "value" | "result" | "counter" | "balance"

num : "0" | nz | nz d | nz d d | nz d d d
nz : "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9"
d : "0"@6 | "1"@6 | "2"@6 | "3"@6 | "4"@6 | "5"@6 | "6"@6 | "7"@6 | "8"@6 | "9"@6

# Double expressions
dexpr : dterm
      | dterm " + "@6 dexpr
      | dterm " - "@6 dexpr

dterm : dfactor
      | dfactor " * "@6 dterm

dfactor : dlit | dvar | "("@2 dexpr ")"@1

dvar : "ratio" | "delta" | "avg"

dlit : ipart "." fpart
ipart : "0" | nz
fpart : dg | dg dg
dg : "0"@2 | "1"@2 | "2"@2 | "3"@2 | "4"@2 | "5"@2 | "6"@2 | "7"@2 | "8"@2 | "9"@2

# String expressions
sexpr : sterm
      | svar strtail

strtail : " + "@3 sterm
        | " + "@3 sterm strtail

sterm : svar | strlit

svar : "msg" | "name" | "line"

strlit : "\"" schars "\""
schars :
       | sc schars
sc : "a"@4 | "b"@4 | "c"@4 | "d"@4 | "e"@4 | "f"@4 | "g"@4 | "h"@4 | "i"@4
   | "j"@4 | "k"@4 | "l"@4 | "m"@4 | "n"@4 | "o"@4 | "p"@4 | "q"@4 | "r"@4
   | "s"@4 | "t"@4 | "u"@4 | "v"@4 | "w"@4 | "x"@4 | "y"@4 | "z"@4 | " "@4

# Vectors
vvar : "data" | "items"
