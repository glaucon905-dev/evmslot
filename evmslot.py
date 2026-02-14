#!/usr/bin/env python3
"""
evmslot - EVM Storage Slot Calculator

Compute storage slots for mappings, dynamic arrays, and nested structures.
Essential for reading private state and checking storage collision in proxies.

Usage:
    evmslot slot 0                           # Simple variable at slot 0
    evmslot mapping 1 0xabc...               # mapping at slot 1, key 0xabc
    evmslot mapping 2 0xabc 100              # nested mapping[0xabc][100]
    evmslot array 3 5                        # dynamic array at slot 3, index 5
    evmslot array 3 5 --offset 2             # array of structs, field offset 2
    evmslot read 0x... 5                     # read slot 5 from contract (RPC)
"""

import argparse
import sys
from eth_hash.auto import keccak


def to_bytes32(value: str | int) -> bytes:
    """Convert a value to 32-byte representation."""
    if isinstance(value, int):
        return value.to_bytes(32, "big")
    
    value = value.strip()
    
    # Handle hex strings
    if value.startswith("0x") or value.startswith("0X"):
        hex_str = value[2:]
        # Pad to 64 hex chars (32 bytes)
        hex_str = hex_str.zfill(64)
        return bytes.fromhex(hex_str)
    
    # Handle decimal strings
    try:
        num = int(value)
        return num.to_bytes(32, "big")
    except ValueError:
        # Treat as string key (rare but possible)
        encoded = value.encode("utf-8")
        return encoded.rjust(32, b"\x00")


def slot_to_hex(slot_bytes: bytes) -> str:
    """Convert slot bytes to hex string."""
    return "0x" + slot_bytes.hex()


def slot_to_int(slot_bytes: bytes) -> int:
    """Convert slot bytes to integer."""
    return int.from_bytes(slot_bytes, "big")


def compute_mapping_slot(base_slot: int, *keys) -> bytes:
    """
    Compute storage slot for mapping access.
    
    For mapping(K => V) at slot s, accessing mapping[k]:
        slot = keccak256(k . s)  where . is concatenation
    
    For nested mapping(K1 => mapping(K2 => V)):
        slot = keccak256(k2 . keccak256(k1 . s))
    """
    current_slot = to_bytes32(base_slot)
    
    for key in keys:
        key_bytes = to_bytes32(key)
        # keccak256(key ++ slot)
        current_slot = keccak(key_bytes + current_slot)
    
    return current_slot


def compute_array_slot(base_slot: int, index: int, element_size: int = 1, field_offset: int = 0) -> bytes:
    """
    Compute storage slot for dynamic array access.
    
    For T[] at slot s, accessing array[i]:
        slot = keccak256(s) + i
    
    For arrays of structs with element_size > 1:
        slot = keccak256(s) + (i * element_size) + field_offset
    """
    base_bytes = to_bytes32(base_slot)
    array_start = keccak(base_bytes)
    array_start_int = int.from_bytes(array_start, "big")
    
    target_slot = array_start_int + (index * element_size) + field_offset
    return to_bytes32(target_slot)


def get_array_length_slot(base_slot: int) -> bytes:
    """
    Get the slot where array length is stored (just the base slot).
    """
    return to_bytes32(base_slot)


def compute_string_slot(base_slot: int, byte_index: int = 0) -> tuple[bytes, str]:
    """
    Compute storage slot for string/bytes storage.
    
    Short strings (<32 bytes): stored in base slot, length*2 in lowest byte
    Long strings (>=32 bytes): length*2+1 in base slot, data at keccak256(slot)
    """
    if byte_index == 0:
        return to_bytes32(base_slot), "base (check length)"
    
    # For long strings, data starts at keccak256(slot)
    base_bytes = to_bytes32(base_slot)
    data_start = keccak(base_bytes)
    data_start_int = int.from_bytes(data_start, "big")
    
    # Each slot holds 32 bytes
    slot_offset = byte_index // 32
    target_slot = data_start_int + slot_offset
    return to_bytes32(target_slot), f"data slot {slot_offset}"


def cmd_slot(args):
    """Simple slot lookup."""
    slot = to_bytes32(args.slot)
    print(f"Slot: {slot_to_hex(slot)}")
    print(f"  Dec: {slot_to_int(slot)}")


def cmd_mapping(args):
    """Compute mapping slot."""
    keys = args.keys
    if not keys:
        print("Error: At least one key required", file=sys.stderr)
        sys.exit(1)
    
    slot = compute_mapping_slot(int(args.base_slot), *keys)
    
    print(f"Mapping slot calculation:")
    print(f"  Base slot: {args.base_slot}")
    print(f"  Keys: {keys}")
    print(f"")
    print(f"Slot: {slot_to_hex(slot)}")
    print(f"  Dec: {slot_to_int(slot)}")


def cmd_array(args):
    """Compute array element slot."""
    slot = compute_array_slot(
        int(args.base_slot),
        int(args.index),
        element_size=args.size,
        field_offset=args.offset
    )
    
    print(f"Array slot calculation:")
    print(f"  Base slot: {args.base_slot} (length stored here)")
    print(f"  Index: {args.index}")
    if args.size > 1:
        print(f"  Element size: {args.size} slots")
    if args.offset > 0:
        print(f"  Field offset: {args.offset}")
    print(f"")
    print(f"Slot: {slot_to_hex(slot)}")
    print(f"  Dec: {slot_to_int(slot)}")


def cmd_string(args):
    """Compute string/bytes slot."""
    slot, note = compute_string_slot(int(args.base_slot), args.byte_index)
    
    print(f"String/bytes slot:")
    print(f"  Base slot: {args.base_slot}")
    print(f"  Byte index: {args.byte_index}")
    print(f"  Note: {note}")
    print(f"")
    print(f"Slot: {slot_to_hex(slot)}")


def cmd_read(args):
    """Read storage slot from contract via RPC."""
    try:
        from web3 import Web3
    except ImportError:
        print("Error: web3 required for read command", file=sys.stderr)
        print("  pip install web3", file=sys.stderr)
        sys.exit(1)
    
    rpc = args.rpc or "https://eth.llamarpc.com"
    w3 = Web3(Web3.HTTPProvider(rpc))
    
    contract = Web3.to_checksum_address(args.contract)
    slot = args.slot if args.slot.startswith("0x") else hex(int(args.slot))
    
    value = w3.eth.get_storage_at(contract, int(slot, 16))
    
    print(f"Contract: {contract}")
    print(f"Slot: {slot}")
    print(f"RPC: {rpc}")
    print(f"")
    print(f"Value: 0x{value.hex()}")
    print(f"  As uint256: {int.from_bytes(value, 'big')}")
    print(f"  As int256:  {int.from_bytes(value, 'big', signed=True)}")
    
    # Try to decode as address if it looks like one
    if value[:12] == b'\x00' * 12 and value[12:] != b'\x00' * 20:
        addr = "0x" + value[12:].hex()
        print(f"  As address: {Web3.to_checksum_address(addr)}")


def cmd_proxy(args):
    """Check common proxy implementation slots."""
    try:
        from web3 import Web3
    except ImportError:
        print("Error: web3 required for proxy command", file=sys.stderr)
        print("  pip install web3", file=sys.stderr)
        sys.exit(1)
    
    rpc = args.rpc or "https://eth.llamarpc.com"
    w3 = Web3(Web3.HTTPProvider(rpc))
    contract = Web3.to_checksum_address(args.contract)
    
    # Known proxy implementation slots
    PROXY_SLOTS = {
        # EIP-1967 implementation slot: bytes32(uint256(keccak256('eip1967.proxy.implementation')) - 1)
        "EIP-1967 implementation": "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",
        # EIP-1967 admin slot
        "EIP-1967 admin": "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103",
        # EIP-1967 beacon slot
        "EIP-1967 beacon": "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50",
        # OpenZeppelin legacy (< 4.5)
        "OZ legacy impl": "0x7050c9e0f4ca769c69bd3a8ef740bc37934f8e2c036e5a723fd8ee048ed3f8c3",
        # EIP-1822 UUPS
        "EIP-1822 UUPS": "0xc5f16f0fcc639fa48a6947836d9850f504798523bf8c9a3a87d5876cf622bcf7",
    }
    
    print(f"Checking proxy slots for {contract}")
    print(f"RPC: {rpc}")
    print("")
    
    found_any = False
    for name, slot in PROXY_SLOTS.items():
        value = w3.eth.get_storage_at(contract, int(slot, 16))
        if value != b'\x00' * 32:
            found_any = True
            # Decode as address (last 20 bytes)
            addr_bytes = value[12:]
            if addr_bytes != b'\x00' * 20:
                addr = Web3.to_checksum_address("0x" + addr_bytes.hex())
                print(f"✓ {name}:")
                print(f"    Slot: {slot}")
                print(f"    Value: {addr}")
                print("")
    
    if not found_any:
        print("No standard proxy slots found.")
        print("Contract may not be a proxy, or uses non-standard slots.")


def cmd_collision(args):
    """Check for storage collision between two slot calculations."""
    slot1 = args.slot1
    slot2 = args.slot2
    
    # Parse slots - support hex or decimal
    if slot1.startswith("0x"):
        s1 = int(slot1, 16)
    else:
        s1 = int(slot1)
    
    if slot2.startswith("0x"):
        s2 = int(slot2, 16)
    else:
        s2 = int(slot2)
    
    if s1 == s2:
        print("⚠️  COLLISION DETECTED!")
        print(f"Both resolve to slot: {hex(s1)}")
    else:
        diff = abs(s1 - s2)
        print("✓ No collision")
        print(f"Slot 1: {hex(s1)}")
        print(f"Slot 2: {hex(s2)}")
        print(f"Distance: {diff} slots")


def main():
    parser = argparse.ArgumentParser(
        description="EVM Storage Slot Calculator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  evmslot slot 5                        # Get slot 5
  evmslot mapping 1 0xdead...           # mapping[addr] at slot 1  
  evmslot mapping 2 0xabc 42            # mapping[addr][42] nested
  evmslot array 3 10                    # array[10] at slot 3
  evmslot array 3 10 --size 3           # struct array, 3 slots per element
  evmslot read 0x... 0                  # Read slot 0 from contract
  evmslot proxy 0x...                   # Check proxy implementation slots
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # slot command
    p_slot = subparsers.add_parser("slot", help="Get slot as hex")
    p_slot.add_argument("slot", help="Slot number (decimal or hex)")
    p_slot.set_defaults(func=cmd_slot)
    
    # mapping command  
    p_map = subparsers.add_parser("mapping", help="Compute mapping slot")
    p_map.add_argument("base_slot", help="Base slot of the mapping")
    p_map.add_argument("keys", nargs="+", help="Key(s) - for nested mappings, provide multiple")
    p_map.set_defaults(func=cmd_mapping)
    
    # array command
    p_arr = subparsers.add_parser("array", help="Compute dynamic array slot")
    p_arr.add_argument("base_slot", help="Base slot of the array")
    p_arr.add_argument("index", help="Array index")
    p_arr.add_argument("--size", type=int, default=1, help="Element size in slots (for structs)")
    p_arr.add_argument("--offset", type=int, default=0, help="Field offset within element")
    p_arr.set_defaults(func=cmd_array)
    
    # string command
    p_str = subparsers.add_parser("string", help="Compute string/bytes slot")
    p_str.add_argument("base_slot", help="Base slot of the string/bytes")
    p_str.add_argument("byte_index", type=int, nargs="?", default=0, help="Byte index (for long strings)")
    p_str.set_defaults(func=cmd_string)
    
    # read command
    p_read = subparsers.add_parser("read", help="Read storage slot from contract")
    p_read.add_argument("contract", help="Contract address")
    p_read.add_argument("slot", help="Slot to read (decimal or hex)")
    p_read.add_argument("--rpc", help="RPC URL (default: eth.llamarpc.com)")
    p_read.set_defaults(func=cmd_read)
    
    # proxy command
    p_proxy = subparsers.add_parser("proxy", help="Check proxy implementation slots")
    p_proxy.add_argument("contract", help="Contract address")
    p_proxy.add_argument("--rpc", help="RPC URL (default: eth.llamarpc.com)")
    p_proxy.set_defaults(func=cmd_proxy)
    
    # collision command
    p_coll = subparsers.add_parser("collision", help="Check if two slots collide")
    p_coll.add_argument("slot1", help="First slot (hex or decimal)")
    p_coll.add_argument("slot2", help="Second slot (hex or decimal)")
    p_coll.set_defaults(func=cmd_collision)
    
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
