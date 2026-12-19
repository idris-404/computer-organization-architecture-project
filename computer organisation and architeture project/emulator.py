import sys
from typing import List, Optional

def sign_extend(value: int, bits: int) -> int:
    """Sign-extend an unsigned 'bits' -wide integer into a P ython signed int."""
    sign_bit = 1 << (bits -1)
    mask = (1<<bits) - 1
    value &= mask
    return (value ^ sign_bit) - sign_bit

def wrap_16(value: int) -> int:
    """wrap integer to an unsigned 16-bit word (0x0000..0xFFFF)."""
    return value & 0xFFFF

class CPU:
    def __init__(self, mem_size: int = 256, max_cycles: int=500):
        self.mem_size=mem_size
        self.max_cycles=max_cycles
        self.regs=[0]*8
        self.memory=[0]*mem_size
        self.pc=0
        self.cycles=0
        self.z_flag=0
        self.halted=False

    def read_reg(self, reg:int) -> int:
        if reg==0:
            return 0
        return wrap_16(self.regs[reg & 0x7])

    def write_reg(self,reg:int,value:int,update_z:bool=True)-> None:
        val16=wrap_16(value)
        if(reg & 0x7) !=0:
            self.regs[reg & 0x7]=val16
        if update_z:
            self.z_flag=1 if val16 == 0 else 0

    def read_mem(self, addr: int) -> int:
        return wrap_16(self.memory[addr % self.mem_size])

    def write_mem(self,addr:int,value:int)->None:
        self.memory[addr % self.mem_size]=wrap_16(value)

    def load_program(self, words:list[int], start_addr: int=0)-> None:
        for offset, word in enumerate(words):
            if start_addr + offset>=self.mem_size:
                raise ValueError("Program exceeds memory size.")
            self.memory[start_addr + offset]=wrap_16(word)

    def decode(self,word:int)->dict:
        word=wrap_16(word)
        opcode=(word>>12)&0xF
        rd=(word>>9)&0x7
        rs1=(word>>6)&0x7
        rs2=(word>>3)&0x7
        imm6_unsigned=word&0x3F
        imm6_signed=sign_extend(imm6_unsigned,6)

        imm6_hi=(word>>9)&0x7
        imm6_lo=word&0x7
        split_imm6_unsigned=(imm6_hi<<3)|imm6_lo
        split_imm6_signed=sign_extend(split_imm6_unsigned,6)

        imm9_unsigned=word&0x1FF
        imm9_signed=sign_extend(imm9_unsigned,9)

        return{
            "word": word,
            "opcode": opcode,
            "rd": rd,
            "rs1": rs1,
            "rs2": rs2,
            "imm6_u": imm6_unsigned,
            "imm6_s": imm6_signed,
            "split_imm6_u": split_imm6_unsigned,
            "split_imm6_s": split_imm6_signed,
            "imm9_u": imm9_unsigned,
            "imm9_s": imm9_signed,
        }

    def step(self) -> Optional[str]:
        if self.halted:
            return "HALTED"
        if self.cycles >= self.max_cycles:
            self.halted = True
            return f"CYCLE_LIMIT_REACHED ({self.max_cycles})"

        instr_word = self.read_mem(self.pc)
        current_pc = self.pc
        self.pc = (self.pc + 1) % self.mem_size
        self.cycles += 1

        f = self.decode(instr_word)
        op = f["opcode"]

        if op == 0b0000:
            res = self.read_reg(f["rs1"]) + self.read_reg(f["rs2"])
            self.write_reg(f["rd"], res)
        elif op == 0b0001:
            res = self.read_reg(f["rs1"]) + self.read_reg(f["rs2"])
            self.write_reg(f["rd"], res)
        elif op == 0b0010:
            res = self.read_reg(f["rs1"]) + self.read_reg(f["rs2"])
            self.write_reg(f["rd"], res)
        elif op == 0b0011:
            res = self.read_reg(f["rs1"]) + self.read_reg(f["rs2"])
            self.write_reg(f["rd"], res)

        elif op == 0b0100:
            res = self.read_reg(f["rs1"]) + f["imm6_s"]
            self.write_reg(f["rd"],res)
        elif op == 0b0101:
            addr = self.read_reg(f["rs1"]) + f["imm6_s"]
            val = self.read_mem(addr)
            self.write_reg(f["rd"],val)

        elif op == 0b0110:
            addr = self.read_reg(f["rs1"]) + f["split_imm6_s"]
            self.write_mem(addr, self.read_reg(f["rs2"]))

        elif op == 0b0111:
            if self.read_reg(f["rs1"]) == self.read_reg(f["rs2"]):
                self.pc = (self.pc + f["split_imm6_s"]) % self.mem_size
        elif op == 0b1000:
            if self.read_reg(f["rs1"]) != self.read_reg(f["rs2"]):
                self.pc = (self.pc + f["split_imm6_s"]) % self.mem_size

        elif op == 0b1001:
            val = (f["imm9_u"] << 7) & 0xFFFF
            self.write_reg(f["rd"], val)

        elif op == 0b1010:
            self.write_reg(f["rd"], self.pc, update_z=False)
            self.pc = (self.pc + f["split_imm6_s"]) % self.mem_size
        elif op == 0b1011:
            self.pc = current_pc
            self.halted = True
            return "HLT"

        else:
            self.halted = True
            return f"UNKNOWN_OPCODE ({op:04b}) at PC={current_pc}"

        return None

    def run(self, trace: bool = False) -> None:
        while not self.halted:
            status = self.step()
            if trace:
                self.print_state(compact_mem=True)
            if status and  status.startswith(("CYCLE_LIMIT","UNKNOWN_OPCODE")):
                print(f"[STOP REASON]: {status}")
                break
    
    def print_state(self, mem_rows: int = 8, compact_mem: bool = False ) -> None:
        print("=" * 64)
        print(
            f"Cycle: {self.cycles:<4} | PC: {self.pc:<3} (0x{self.pc:04X}) |"
             f"Z {self.z_flag} | Halted: {self.halted}"
        )      
        print("-" * 64)
        print("Registers:")
        for r in range(8):
            val = self.read_reg(r)
            sval = sign_extend(val, 16)
            print(f" R{r}: 0x{val:04X} | dec: {val:<5} | signed: {sval:<6}", end="  ")
            if r % 2 == 1:
                print()

        if not compact_mem:
            print("-" * 64)
            print(f"Memory (first {mem_rows * 8} words, 8 per row):")
            for row in range(mem_rows):
                base = row * 8
                cells = [f"{self.memory[base + col]:04X}" for col in range(8)]
                print(f"  0x{base:02X} ({base:<3}): " + " ".join(cells))
        print("=" * 64)  


def parse_hex_or_bin_file(filepath: str) -> List[int]:
    """Read lines containing hex (e.g, 0x46A5 or 46A5) or 16-bit binary strings."""
    words = []
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            token = line.strip().split("#")[0].split(";")[0].strip()
            if not token:
                continue
            if token.startswith(("0x", "0X")):
                words.append(int(token, 16))
            elif len(token) == 16 and set(token) <= {"0", "1"}:
                words.append(int(token, 2))
            else:
                words.append(int(token, 16))
    return words

if __name__ == "__main__":
    if len(sys.argv) > 1:
        program = parse_hex_or_bin_file(sys.argv[1])
    else:
        program = [0x4A03, 0x4C04, 0x0EB0, 0x6038, 0xB000]

    cpu = CPU(mem_size=256, max_cycles=100)
    cpu.load_program(program)
    cpu.run(trace=False)
    cpu.print_state(mem_rows=4, compact_mem=False)



    
                
        
        

        



