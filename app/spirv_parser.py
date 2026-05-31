import struct
import json
import logging
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Any, Set

logger = logging.getLogger(__name__)


@dataclass
class SPIRVVariable:
    name: str
    location: Optional[int] = None
    type: str = "unknown"
    binding: Optional[int] = None
    set: Optional[int] = None
    offset: Optional[int] = None
    size: Optional[int] = None


@dataclass
class SPIRVEntryPoint:
    name: str
    execution_model: str
    interface: List[str] = field(default_factory=list)


@dataclass
class SPIRVMetadata:
    entry_points: List[SPIRVEntryPoint] = field(default_factory=list)
    inputs: List[SPIRVVariable] = field(default_factory=list)
    outputs: List[SPIRVVariable] = field(default_factory=list)
    uniforms: List[SPIRVVariable] = field(default_factory=list)
    storage_buffers: List[SPIRVVariable] = field(default_factory=list)
    version: str = "1.0"
    generator: str = "unknown"
    parse_errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entry_points": [asdict(ep) for ep in self.entry_points],
            "inputs": [asdict(v) for v in self.inputs],
            "outputs": [asdict(v) for v in self.outputs],
            "uniforms": [asdict(v) for v in self.uniforms],
            "storage_buffers": [asdict(v) for v in self.storage_buffers],
            "version": self.version,
            "generator": self.generator,
            "parse_errors": self.parse_errors
        }


class SPIRVParseError(Exception):
    pass


class SPIRVParser:
    SPIRV_MAGIC = 0x07230203
    
    OpCapability = 17
    OpMemoryModel = 14
    OpEntryPoint = 15
    OpExecutionMode = 16
    OpTypeVoid = 19
    OpTypeBool = 20
    OpTypeInt = 21
    OpTypeFloat = 22
    OpTypeVector = 23
    OpTypeMatrix = 24
    OpTypeImage = 25
    OpTypeSampler = 26
    OpTypeSampledImage = 27
    OpTypeArray = 28
    OpTypeRuntimeArray = 29
    OpTypeStruct = 30
    OpTypeOpaque = 31
    OpTypePointer = 32
    OpTypeFunction = 33
    OpConstant = 43
    OpVariable = 59
    OpDecorate = 71
    OpMemberDecorate = 72
    OpName = 5
    OpMemberName = 6
    
    ExecutionModel = {
        0: "Vertex",
        1: "TessellationControl",
        2: "TessellationEvaluation",
        3: "Geometry",
        4: "Fragment",
        5: "GLCompute",
        6: "Kernel",
        7: "TaskNV",
        8: "MeshNV",
        9: "RayGenerationNV",
        10: "IntersectionNV",
        11: "AnyHitNV",
        12: "ClosestHitNV",
        13: "MissNV",
        14: "CallableNV"
    }
    
    StorageClass = {
        0: "UniformConstant",
        1: "Input",
        2: "Uniform",
        3: "Output",
        4: "Workgroup",
        5: "CrossWorkgroup",
        6: "Private",
        7: "Function",
        8: "Generic",
        9: "PushConstant",
        10: "AtomicCounter",
        11: "Image",
        12: "StorageBuffer"
    }
    
    Decoration = {
        0: "RelaxedPrecision",
        1: "SpecId",
        2: "Block",
        3: "BufferBlock",
        4: "RowMajor",
        5: "ColMajor",
        6: "ArrayStride",
        7: "MatrixStride",
        8: "GLSLShared",
        9: "GLSLPacked",
        10: "CPacked",
        11: "BuiltIn",
        12: "NoPerspective",
        13: "Flat",
        14: "Patch",
        15: "Centroid",
        16: "Sample",
        17: "Invariant",
        18: "Restrict",
        19: "Aliased",
        20: "Volatile",
        21: "Constant",
        22: "Coherent",
        23: "NonWritable",
        24: "NonReadable",
        25: "Uniform",
        30: "Location",
        31: "Component",
        32: "Index",
        33: "Binding",
        34: "DescriptorSet",
        35: "Offset",
        36: "XfbBuffer",
        37: "XfbStride",
        38: "FuncParamAttr",
        39: "FPRoundingMode",
        40: "FPFastMathMode",
        41: "LinkageAttributes",
        42: "NoContraction",
        43: "InputAttachmentIndex",
        44: "Alignment",
        45: "MaxByteOffset",
        46: "AlignmentId",
        47: "MaxByteOffsetId",
        48: "NoSignedWrap",
        49: "NoUnsignedWrap"
    }

    def __init__(self):
        self.metadata = SPIRVMetadata()
        self.names: Dict[int, str] = {}
        self.decorations: Dict[int, Dict[str, Any]] = {}
        self.member_names: Dict[int, Dict[int, str]] = {}
        self.member_decorations: Dict[int, Dict[int, Dict[str, Any]]] = {}
        self.variables: Dict[int, Dict[str, Any]] = {}
        self.types: Dict[int, Dict[str, Any]] = {}
        self.type_sizes: Dict[int, int] = {}

    def _add_error(self, error_msg: str):
        logger.warning(f"SPIR-V parse warning: {error_msg}")
        self.metadata.parse_errors.append(error_msg)

    def parse(self, spirv_data: bytes) -> SPIRVMetadata:
        self.metadata = SPIRVMetadata()
        self.names.clear()
        self.decorations.clear()
        self.member_names.clear()
        self.member_decorations.clear()
        self.variables.clear()
        self.types.clear()
        self.type_sizes.clear()

        if len(spirv_data) < 20:
            raise SPIRVParseError("Invalid SPIR-V file: too small")
        
        if len(spirv_data) % 4 != 0:
            self._add_error(f"SPIR-V file size is not a multiple of 4: {len(spirv_data)} bytes")
            spirv_data = spirv_data[:len(spirv_data) - (len(spirv_data) % 4)]
        
        word_count = len(spirv_data) // 4
        try:
            words = list(struct.unpack(f'<{word_count}I', spirv_data))
        except Exception as e:
            raise SPIRVParseError(f"Failed to unpack SPIR-V binary: {e}")
        
        if len(words) < 5:
            raise SPIRVParseError(f"SPIR-V file too small: only {len(words)} words, need at least 5")
        
        if words[0] != self.SPIRV_MAGIC:
            raise SPIRVParseError(f"Invalid SPIR-V magic number: 0x{words[0]:08x}")
        
        try:
            version = words[1]
            major = (version >> 16) & 0xFF
            minor = (version >> 8) & 0xFF
            self.metadata.version = f"{major}.{minor}"
            self.metadata.generator = f"0x{words[2]:08x}"
        except Exception as e:
            self._add_error(f"Failed to parse version header: {e}")
            self.metadata.version = "unknown"
            self.metadata.generator = "unknown"
        
        pc = 5
        instruction_count = 0
        max_instructions = 100000
        
        while pc < len(words):
            instruction_count += 1
            if instruction_count > max_instructions:
                self._add_error(f"Exceeded maximum instruction count ({max_instructions})")
                break
            
            try:
                header_word = words[pc]
            except IndexError:
                self._add_error(f"Instruction header out of bounds at pc={pc}")
                break
            
            word_count = header_word >> 16
            opcode = header_word & 0xFFFF
            
            if word_count == 0:
                self._add_error(f"Zero word count at pc={pc}, opcode={opcode}")
                break
            
            if word_count > 1000:
                self._add_error(f"Suspiciously large word count {word_count} at pc={pc}, opcode={opcode}")
                pc += 1
                continue
            
            next_pc = pc + word_count
            if next_pc > len(words):
                self._add_error(f"Instruction exceeds bounds at pc={pc}: word_count={word_count}, remaining={len(words) - pc}")
                break
            
            try:
                operands = words[pc + 1:next_pc]
            except Exception as e:
                self._add_error(f"Failed to extract operands at pc={pc}: {e}")
                pc += 1
                continue
            
            try:
                self._parse_instruction(opcode, operands)
            except Exception as e:
                self._add_error(f"Failed to parse instruction {opcode} at pc={pc}: {e}")
            
            pc = next_pc
        
        try:
            self._process_metadata()
        except Exception as e:
            self._add_error(f"Failed to process metadata: {e}")
        
        return self.metadata

    def _parse_instruction(self, opcode: int, operands: List[int]):
        try:
            if opcode == self.OpName:
                if len(operands) >= 2:
                    target_id = operands[0]
                    name = self._parse_string(operands[1:])
                    self.names[target_id] = name
            
            elif opcode == self.OpMemberName:
                if len(operands) >= 3:
                    type_id = operands[0]
                    member = operands[1]
                    name = self._parse_string(operands[2:])
                    if type_id not in self.member_names:
                        self.member_names[type_id] = {}
                    self.member_names[type_id][member] = name
            
            elif opcode == self.OpEntryPoint:
                if len(operands) >= 3:
                    execution_model = operands[0]
                    entry_point_id = operands[1]
                    name = self._parse_string(operands[2:3])
                    interface = operands[3:] if len(operands) > 3 else []
                    
                    ep = SPIRVEntryPoint(
                        name=name,
                        execution_model=self.ExecutionModel.get(execution_model, f"Unknown({execution_model})"),
                        interface=[self.names.get(i, f"var_{i}") for i in interface]
                    )
                    self.metadata.entry_points.append(ep)
            
            elif opcode == self.OpDecorate:
                if len(operands) >= 2:
                    target_id = operands[0]
                    decoration = operands[1]
                    params = operands[2:] if len(operands) > 2 else []
                    
                    if target_id not in self.decorations:
                        self.decorations[target_id] = {}
                    
                    dec_name = self.Decoration.get(decoration, str(decoration))
                    if len(params) == 1:
                        self.decorations[target_id][dec_name] = params[0]
                    elif len(params) > 1:
                        self.decorations[target_id][dec_name] = params
                    else:
                        self.decorations[target_id][dec_name] = True
            
            elif opcode == self.OpMemberDecorate:
                if len(operands) >= 3:
                    type_id = operands[0]
                    member = operands[1]
                    decoration = operands[2]
                    params = operands[3:] if len(operands) > 3 else []
                    
                    if type_id not in self.member_decorations:
                        self.member_decorations[type_id] = {}
                    if member not in self.member_decorations[type_id]:
                        self.member_decorations[type_id][member] = {}
                    
                    dec_name = self.Decoration.get(decoration, str(decoration))
                    if len(params) == 1:
                        self.member_decorations[type_id][member][dec_name] = params[0]
                    elif len(params) > 1:
                        self.member_decorations[type_id][member][dec_name] = params
                    else:
                        self.member_decorations[type_id][member][dec_name] = True
            
            elif opcode == self.OpVariable:
                if len(operands) >= 3:
                    result_type = operands[0]
                    result_id = operands[1]
                    storage_class = operands[2]
                    
                    self.variables[result_id] = {
                        "type_id": result_type,
                        "storage_class": storage_class,
                        "name": self.names.get(result_id, f"var_{result_id}")
                    }
            
            elif opcode == self.OpTypeStruct:
                if len(operands) >= 2:
                    result_id = operands[0]
                    member_types = operands[1:] if len(operands) > 1 else []
                    self.types[result_id] = {
                        "kind": "struct",
                        "members": member_types,
                        "name": self.names.get(result_id, f"struct_{result_id}")
                    }
            
            elif opcode in [self.OpTypeInt, self.OpTypeFloat]:
                if len(operands) >= 3:
                    result_id = operands[0]
                    width = operands[1]
                    self.types[result_id] = {
                        "kind": "scalar",
                        "type": "int" if opcode == self.OpTypeInt else "float",
                        "width": width
                    }
                    self.type_sizes[result_id] = width // 8
            
            elif opcode == self.OpTypeVector:
                if len(operands) >= 4:
                    result_id = operands[0]
                    component_type = operands[1]
                    component_count = operands[2]
                    self.types[result_id] = {
                        "kind": "vector",
                        "component_type": component_type,
                        "count": component_count
                    }
                    comp_size = self.type_sizes.get(component_type, 4)
                    self.type_sizes[result_id] = comp_size * component_count
            
            elif opcode == self.OpTypeMatrix:
                if len(operands) >= 4:
                    result_id = operands[0]
                    column_type = operands[1]
                    column_count = operands[2]
                    self.types[result_id] = {
                        "kind": "matrix",
                        "column_type": column_type,
                        "count": column_count
                    }
                    col_size = self.type_sizes.get(column_type, 16)
                    self.type_sizes[result_id] = col_size * column_count
            
            elif opcode == self.OpTypePointer:
                if len(operands) >= 3:
                    result_id = operands[0]
                    storage_class = operands[1]
                    pointee_type = operands[2]
                    self.types[result_id] = {
                        "kind": "pointer",
                        "storage_class": storage_class,
                        "pointee_type": pointee_type
                    }
            
            elif opcode == self.OpTypeArray:
                if len(operands) >= 3:
                    result_id = operands[0]
                    element_type = operands[1]
                    length_id = operands[2]
                    self.types[result_id] = {
                        "kind": "array",
                        "element_type": element_type,
                        "length_id": length_id
                    }
            
            elif opcode == self.OpTypeRuntimeArray:
                if len(operands) >= 2:
                    result_id = operands[0]
                    element_type = operands[1]
                    self.types[result_id] = {
                        "kind": "runtime_array",
                        "element_type": element_type
                    }
        
        except Exception as e:
            self._add_error(f"Error processing opcode {opcode}: {e}")

    def _parse_string(self, words: List[int]) -> str:
        if not words:
            return ""
        
        result = []
        max_chars = 1024
        char_count = 0
        
        for word in words:
            for i in range(4):
                try:
                    byte = (word >> (i * 8)) & 0xFF
                except Exception:
                    continue
                
                if byte == 0:
                    return ''.join(result)
                
                char_count += 1
                if char_count > max_chars:
                    self._add_error("String exceeds maximum length, truncating")
                    return ''.join(result)
                
                try:
                    result.append(chr(byte))
                except Exception:
                    result.append('?')
        
        return ''.join(result)

    def _process_metadata(self):
        for var_id, var_info in self.variables.items():
            try:
                storage_class = var_info.get("storage_class", 0)
                name = var_info.get("name", f"var_{var_id}")
                decs = self.decorations.get(var_id, {})
                
                type_id = var_info.get("type_id")
                type_name = self._get_type_name(type_id) if type_id else "unknown"
                
                variable = SPIRVVariable(
                    name=name,
                    location=decs.get("Location"),
                    binding=decs.get("Binding"),
                    set=decs.get("DescriptorSet"),
                    offset=decs.get("Offset"),
                    type=type_name
                )
                
                sc_name = self.StorageClass.get(storage_class, f"Unknown({storage_class})")
                
                if sc_name == "Input":
                    self.metadata.inputs.append(variable)
                elif sc_name == "Output":
                    self.metadata.outputs.append(variable)
                elif sc_name == "Uniform" or sc_name == "UniformConstant":
                    self.metadata.uniforms.append(variable)
                elif sc_name == "StorageBuffer":
                    self.metadata.storage_buffers.append(variable)
            
            except Exception as e:
                self._add_error(f"Failed to process variable {var_id}: {e}")
                continue

    def _get_type_name(self, type_id: int, visited: Optional[Set[int]] = None) -> str:
        if visited is None:
            visited = set()
        
        if type_id in visited:
            return "recursive_type"
        visited.add(type_id)
        
        if type_id not in self.types:
            return "unknown"
        
        try:
            t = self.types[type_id]
            kind = t.get("kind", "unknown")
            
            if kind == "scalar":
                return f"{t.get('type', 'scalar')}{t.get('width', 32)}"
            elif kind == "vector":
                comp_type = self._get_type_name(t.get("component_type", 0), visited)
                return f"vec{t.get('count', 4)}<{comp_type}>"
            elif kind == "matrix":
                col_type = self._get_type_name(t.get("column_type", 0), visited)
                return f"mat{t.get('count', 4)}<{col_type}>"
            elif kind == "struct":
                return t.get("name", f"struct_{type_id}")
            elif kind == "pointer":
                pointee = self._get_type_name(t.get("pointee_type", 0), visited)
                return f"ptr<{pointee}>"
            elif kind == "array":
                elem_type = self._get_type_name(t.get("element_type", 0), visited)
                return f"{elem_type}[]"
            elif kind == "runtime_array":
                elem_type = self._get_type_name(t.get("element_type", 0), visited)
                return f"{elem_type}[?]"
            
            return kind
        
        except Exception as e:
            self._add_error(f"Failed to get type name for {type_id}: {e}")
            return "error_type"
