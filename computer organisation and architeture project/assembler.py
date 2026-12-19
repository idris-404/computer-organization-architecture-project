import re #allows for pattern matching registers
import sys #system module to read filenames passed from command line
OPCODES={
    "ADD":0, "SUB":1, "AND":2, "OR":3,
    "ADDI":4, "LW":5, "SW":6, "BEQ":7, 
    "BNE":8, "LUI":9,"JAL":10, "HLT":11,
    } #maps human readable code to it's 4-bit numeric code

def parse_reg(token:str)->int:#turns register text into whole intergers eg "R2"to integer 2
    token=token.upper().strip()
    if not re.match(r"^R[0-7]$",token):
        raise ValueError(f"invalid register `{token}`.must be R0-R7")# checks that string is followed by single digit between 0 and 7 and stops execution with any invalid registers eg R10
    return int(token[1]) 

def parse_imm(token:str, min_val:int, max_val:int )->int:
    val=int(token.strip(),0)#enforces bit-width limits and parses immediate string then converts the string into and integer supporting decimal, hex and binary
    if not(min_val <= val <= max_val):#the signed/unsigned range check
        raise ValueError(f"value`{val}` out of range({min_val}`{max_val}`).")#raises awareness of bit overflow
    return val 

def parse_mem(token:str)->tuple[int,int]:#splits memomoray operand as offset(rs1)
    match=re.match(r"^(.+)\((.+)\)$",token.strip())
    if not match:
        raise ValueError(f"invalid memory operand `{token}`. Expected format:offset(Rs1)")
    offset = parse_imm(match.group(1), -32, 31)#validates if the offset fits in 6 bit field
    base_reg = parse_reg(match.group(2))# extracts register base numbeer inside paranthesis
    return offset, base_reg

def pack_split_imm6(op:int, rs1:int, rs2:int, imm6:int)->int: # splits imm6 into two
    imm6_u=imm6 & 0x3F #converts negative numbers to a clean 6 bit complement pattern 
    imm6_hi=(imm6_u>>3) & 0x7 #allows for 3 shifts to the right to isolate the upper 3 bits
    imm6_lo=imm6_u & 0x7 #isolates the lower 3 bits 
    return(op<<12)|(imm6_hi<<9)|(rs1<<6)|(rs2<<3)| imm6_lo

def resolve_offset(token:str, symbols:dict, current_pc:int, bits:int)->int: #computes pc relative branch or jump offset from label or raw number 
    token=token.strip()
    if token in symbols:
        offset=symbols[token]-(current_pc + 1)
    else:
        offset=int(token,0)
    min_val= -(1<<(bits -1)) # computes minimum signed value for bits 
    max_val= (1<<(bits-1))-1 #computes the maximum signed value for bits 
    if not(min_val <= offset <= max_val):
         raise ValueError(f"Jump/branch `{offset}` out of {bits}-bits singed range({min_val}...{max_val}).")
    return offset & ((1<<bits)-1)

def assemble(source_code): #takes raw asm text & returns machine words,labels and parsed lines
    clean_lines=[]
    symbols ={}
    address=0
#pass 1 loop that deals with detection of labels, preventing of duplication, and saving of information
    for line_num,raw_line in enumerate(source_code.splitlines(), 1):
        code=raw_line.split(';')[0].strip()
        if not code:
            continue
        if":"in code:
            label, code =[part.strip() for part in code.split(":",1)]
            if label in symbols:
                raise ValueError(f"line {line_num}: Duplicate label `{label}`")
            symbols[label]=address

        if code:
            clean_lines.append((line_num, address, code))
            address += 1
#pass 2 loop        
    machine_code=[]
    for line_num,addr,code in clean_lines:
        parts=[p for p in re.split(r"[,\s]+", code )if p]
        cmd = parts[0].upper()
        if cmd not in OPCODES:
            raise ValueError(f'line{line_num}: unknown instruction:{cmd}')
        op=OPCODES[cmd]

        if cmd== "HLT":
            word=op<<12 #encodes halt with lower bits 0
        elif cmd in ("ADD","SUB", "AND","OR"):
            rd, rs1, rs2=parse_reg(parts[1]),parse_reg(parts[2]),parse_reg(parts[3])
            word=(op<<12)| (rd<<9)|(rs1<<6)|(rs2<<3) # handles r type instructions 
        elif cmd =="ADDI":
            rd, rs1, =parse_reg(parts[1]),parse_reg(parts[2])
            imm6=parse_imm(parts[3],-32,31) & 0x3F
            word=(op<<12)| (rd<<9)|(rs1<<6)|imm6 #handles i type arithmetic 
        elif cmd =="LW":
            rd=parse_reg(parts[1])
            imm6, rs1= parse_mem(parts[2]) 
            word=(op<<12)| (rs1<<9)|(rs2<<6)|(imm6 & 0x3F) #handles i type memory loading 
        elif cmd =="SW":
            rs2=parse_reg(parts[1])
            imm6, rs1= parse_mem(parts[2])
            word=pack_split_imm6(op,rs1,rs2,imm6) #handles s type memory loading
        elif cmd ==("BEQ", "BNE"):
            rs1, rs2, addr6=parse_reg(parts[1],parse_reg(parts[2]))
            offset6=resolve_offset(parts[3],symbols,addr,6)
            word=pack_split_imm6(op,rs1,rs2,offset6) #handles b type conditional branches resolving the label offset and packing it with pack_split_imm
        elif cmd =="LUI":
             rd = parse_reg(parts[1])
             imm9=parse_imm(parts[2],0,511)
             word=(op<<12)| (rd<<9)|imm9 #handles u type upper immediate packing unsigned 9 bit 
        elif cmd =="JAL":
            rd=parse_reg(parts[1]) if len(parts) == 3 else 1
            offset9= resolve_offset(parts[-1],symbols,addr,9)
            word=(op<<12)|(rd<<9)| offset9 #handles j type jump and link packing 9 bit signed offset 

        machine_code.append(word)

    return machine_code,symbols,clean_lines
#reads the asm files from disk assembles it and writes the enitre assembly source code 
def assemble_file(asm_filename:str):
    with open(asm_filename, "r", encoding="utf-8") as f:
        source=f.read()

    binary_words,symbol_table,parsed= assemble(source)
    bin_filename=asm_filename.rsplit(".",1)[0]+".bin"

    with open(bin_filename,"w", encoding="utf-8")as f:
        for word in binary_words:
            f.write(f"{word:016b}\n")

    print(f"Assembled:{asm_filename}->{bin_filename}")
    print("symbol table:", symbol_table)
    print("machine code:")
    for(_,addr,text),word in zip(parsed, binary_words):
        print(f"[{addr:02d}] {text:<22}->{word:016b} (0x{word:04X})")
    print()

if __name__=="__main__":
    target= sys.argv[1] if len(sys.argv)>1 else "test1.asm"

    assemble_file(target)


        

