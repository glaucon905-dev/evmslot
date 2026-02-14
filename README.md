# evmslot

EVM Storage Slot Calculator - compute storage slots for mappings, dynamic arrays, and proxies.

Essential for:
- Reading private contract state
- Checking storage collision in proxy upgrades  
- Understanding contract storage layout
- Bug bounty / security research

## Installation

```bash
pip install evmslot

# With RPC support (read/proxy commands)
pip install evmslot[rpc]
```

## Usage

### Basic Slots

```bash
# Get slot as hex
evmslot slot 5
# Slot: 0x0000000000000000000000000000000000000000000000000000000000000005
```

### Mappings

```bash
# mapping(address => uint) balances at slot 0
# balances[0xdead...]
evmslot mapping 0 0xdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef

# Nested mapping: mapping(address => mapping(uint => bool))
# allowances[addr][tokenId]
evmslot mapping 1 0xdead... 42
```

**How it works:**
- Simple mapping: `keccak256(key ++ slot)`
- Nested: `keccak256(key2 ++ keccak256(key1 ++ slot))`

### Dynamic Arrays

```bash
# uint[] numbers at slot 3, get numbers[10]
evmslot array 3 10

# Array of structs (3 slots each), get items[5].field2
evmslot array 3 5 --size 3 --offset 1
```

**How it works:**
- Array length stored at base slot
- Elements start at `keccak256(slot)`
- Element i at: `keccak256(slot) + i * element_size + field_offset`

### Strings/Bytes

```bash
# String at slot 2
evmslot string 2

# Long string data (byte 64 onwards)
evmslot string 2 64
```

### Read from Chain

Requires `pip install evmslot[rpc]`

```bash
# Read slot from contract
evmslot read 0x1234... 0

# Check proxy implementation slots (EIP-1967, etc.)
evmslot proxy 0x1234...
```

### Collision Check

```bash
# Check if two slots collide
evmslot collision 0x123... 0x456...
```

## Storage Layout Reference

| Type | Length Slot | Data Location |
|------|-------------|---------------|
| `T[]` | base slot | `keccak256(slot) + index` |
| `mapping(K=>V)` | N/A | `keccak256(key ++ slot)` |
| `string`/`bytes` | base slot | short: base slot, long: `keccak256(slot)` |

## Proxy Slots (EIP-1967)

| Purpose | Slot |
|---------|------|
| Implementation | `0x360894...` (keccak256("eip1967.proxy.implementation") - 1) |
| Admin | `0xb53127...` |
| Beacon | `0xa3f0ad...` |

## Examples

### Read USDC totalSupply

```bash
# USDC proxy on mainnet
evmslot proxy 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48

# Read slot 0 (usually totalSupply for ERC20)
evmslot read 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48 0
```

### Find User Balance in Mapping

```bash
# Assume balances mapping at slot 2
evmslot mapping 2 0xYourAddress
# Then read that computed slot
evmslot read 0xTokenContract <computed_slot>
```

## License

MIT
