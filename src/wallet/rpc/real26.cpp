// Distribuído sob a licença MIT. Consulte o arquivo COPYING.
#include <chainparams.h>
#include <consensus/amount.h>
#include <crypto/chacha20poly1305.h>
#include <crypto/hmac_sha256.h>
#include <hash.h>
#include <interfaces/chain.h>
#include <key_io.h>
#include <node/types.h>
#include <policy/policy.h>
#include <random.h>
#include <rpc/protocol.h>
#include <rpc/util.h>
#include <script/descriptor.h>
#include <script/interpreter.h>
#include <script/real26_mldsa65.h>
#include <script/signingprovider.h>
#include <support/cleanse.h>
#include <util/strencodings.h>
#include <util/time.h>
#include <wallet/crypter.h>
#include <wallet/rpc/util.h>
#include <wallet/wallet.h>

#include <oqs/oqs.h>

#include <algorithm>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>

extern "C" void OQS_SHA3_shake256(uint8_t*, size_t, const uint8_t*, size_t);
extern "C" int PQCP_MLDSA_NATIVE_MLDSA65_C_keypair_internal(uint8_t*, uint8_t*, const uint8_t*);

namespace wallet {
namespace {
const std::string MLDSA65_KEY{"real26mldsa65v1"};
const std::string MLDSA65_EXTRA_KEYS{"real26mldsa65extra"};
const std::string MLDSA65_SEED_POOL{"real26seedpoolv1"};
constexpr uint16_t LEGACY_SEED_RECEIVE_COUNT{16};
constexpr uint16_t SEED_RECEIVE_COUNT{1024};
constexpr uint8_t MLDSA65_AUTHENTICATED{2};
constexpr uint8_t MLDSA65_DETERMINISTIC{3};
constexpr size_t MLDSA65_SECRET_SIZE{OQS_SIG_ml_dsa_65_length_secret_key};

struct Mldsa65Record {
    std::vector<unsigned char> public_key;
    uint256 iv;
    std::vector<unsigned char> ciphertext;

    uint8_t version{1};

    SERIALIZE_METHODS(Mldsa65Record, obj)
    {
        READWRITE(obj.public_key, obj.iv, obj.ciphertext);
        if constexpr (ser_action.ForRead()) {
            if (s.empty()) {
                obj.version = 1;
                return;
            }
        }
        READWRITE(obj.version);
        if constexpr (ser_action.ForRead()) {
            if ((obj.version != MLDSA65_AUTHENTICATED && obj.version != MLDSA65_DETERMINISTIC) || !s.empty()) {
                throw std::ios_base::failure("Formato da chave REAL-26 inválido.");
            }
        }
    }
};

struct Mldsa65ExtraRecord {
    Mldsa65Record record;

    SERIALIZE_METHODS(Mldsa65ExtraRecord, obj)
    {
        READWRITE(obj.record.public_key, obj.record.iv, obj.record.ciphertext);
    }
};

struct Mldsa65ExtraStore {
    std::vector<Mldsa65ExtraRecord> records;
    uint256 tag;

    SERIALIZE_METHODS(Mldsa65ExtraStore, obj)
    {
        READWRITE(obj.records, obj.tag);
        if constexpr (ser_action.ForRead()) {
            if (!s.empty()) throw std::ios_base::failure("Formato da lista de chaves REAL-26 inválido.");
        }
    }
};

uint256 ExtraRecordsTag(const std::vector<Mldsa65ExtraRecord>& records, const CKeyingMaterial& master)
{
    static constexpr unsigned char domain[]{"REAL-26 ML-DSA-65 address inventory v1"};
    const auto digest = (HashWriter{} << records).GetSHA256();
    uint256 tag;
    CHMAC_SHA256(master.data(), master.size())
        .Write(domain, sizeof(domain) - 1).Write(digest.begin(), digest.size()).Finalize(tag.begin());
    return tag;
}

std::vector<Mldsa65ExtraRecord> ReadExtraRecords(CWallet& wallet, const CKeyingMaterial* master = nullptr)
    EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet)
{
    auto batch = wallet.GetDatabase().MakeBatch();
    Mldsa65ExtraStore store;
    if (!batch->Read(MLDSA65_EXTRA_KEYS, store)) {
        if (batch->Exists(MLDSA65_EXTRA_KEYS)) {
            throw JSONRPCError(RPC_WALLET_ERROR, "Registros adicionais ML-DSA-65 inválidos.");
        }
        return {};
    }
    if (store.records.size() < 2) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Registros adicionais ML-DSA-65 inválidos.");
    }
    if (master) {
        const uint256 expected = ExtraRecordsTag(store.records, *master);
        if (!TimingResistantEqual(std::span{std::as_const(store.tag).begin(), store.tag.size()},
                                 std::span{expected.begin(), expected.size()})) {
            throw JSONRPCError(RPC_WALLET_ERROR, "Falha de integridade na lista de chaves ML-DSA-65.");
        }
    }
    for (auto& entry : store.records) entry.record.version = MLDSA65_AUTHENTICATED;
    return std::move(store.records);
}

void CheckWallet(const CWallet& wallet) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet)
{
    if (!Params().GetConsensus().real26_mldsa65) throw JSONRPCError(RPC_WALLET_ERROR, "Esta operação requer uma rede REAL-26.");
    if (wallet.IsWalletFlagSet(WALLET_FLAG_DISABLE_PRIVATE_KEYS) || !wallet.HasEncryptionKeys()) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Use uma carteira do Core criptografada e com chaves privadas habilitadas.");
    }
}

std::vector<unsigned char> Mldsa65Program(const Mldsa65Record& record)
{
    if (record.public_key.size() != OQS_SIG_ml_dsa_65_length_public_key) {
        throw JSONRPCError(RPC_WALLET_ERROR, "O registro da chave ML-DSA-65 está inválido.");
    }
    HashWriter hash;
    hash.write(std::as_bytes(std::span{record.public_key}));
    const uint256 digest = hash.GetSHA256();
    return {digest.begin(), digest.end()};
}

CKeyingMaterial Real26RecordKey(const CKeyingMaterial& master_key, const uint256& salt, uint8_t version)
{
    static constexpr unsigned char domain[]{"REAL-26 ML-DSA-65 wallet key v2"};
    CKeyingMaterial key(AEADChaCha20Poly1305::KEYLEN);
    CHMAC_SHA256 hmac(master_key.data(), master_key.size());
    hmac.Write(domain, sizeof(domain) - 1).Write(salt.begin(), salt.size());
    if (version == MLDSA65_DETERMINISTIC) hmac.Write(&version, 1);
    hmac.Finalize(key.data());
    return key;
}

void EncryptReal26Record(Mldsa65Record& record, const CKeyingMaterial& master_key, const CKeyingMaterial& secret,
                         uint8_t version = MLDSA65_AUTHENTICATED)
{
    // Cada gravação deriva uma chave nova com um salt aleatório de 256 bits.
    record.iv = GetRandHash();
    const auto key = Real26RecordKey(master_key, record.iv, version);
    AEADChaCha20Poly1305 cipher(std::as_bytes(std::span{key}));
    record.ciphertext.resize(secret.size() + AEADChaCha20Poly1305::EXPANSION);
    cipher.Encrypt(std::as_bytes(std::span{secret}), std::as_bytes(std::span{record.public_key}), {},
                   std::as_writable_bytes(std::span{record.ciphertext}));
    record.version = version;
}

void UnlockReal26Record(CWallet& wallet, Mldsa65Record& record, const CKeyingMaterial& master_key,
                        CKeyingMaterial& secret) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet)
{
    if (master_key.empty() || record.public_key.size() != OQS_SIG_ml_dsa_65_length_public_key) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Registro da chave ML-DSA-65 inválido.");
    }
    if (record.version >= MLDSA65_AUTHENTICATED) {
        const auto key = Real26RecordKey(master_key, record.iv, record.version);
        AEADChaCha20Poly1305 cipher(std::as_bytes(std::span{key}));
        secret.resize(MLDSA65_SECRET_SIZE);
        if (record.ciphertext.size() != secret.size() + AEADChaCha20Poly1305::EXPANSION ||
            !cipher.Decrypt(std::as_bytes(std::span{record.ciphertext}), std::as_bytes(std::span{record.public_key}), {},
                            std::as_writable_bytes(std::span{secret}))) {
            throw JSONRPCError(RPC_WALLET_ERROR, "Falha de integridade no registro da chave ML-DSA-65.");
        }
        return;
    }

    // CBC não autentica a chave. Verifique o par legado antes de migrar.
    static constexpr unsigned char challenge[]{"REAL-26 ML-DSA-65 wallet migration"};
    std::vector<unsigned char> signature(OQS_SIG_ml_dsa_65_length_signature);
    size_t size{0};
    if (!DecryptSecret(master_key, record.ciphertext, record.iv, secret) || secret.size() != MLDSA65_SECRET_SIZE ||
        OQS_SIG_ml_dsa_65_sign(signature.data(), &size, challenge, sizeof(challenge) - 1, secret.data()) != OQS_SUCCESS ||
        OQS_SIG_ml_dsa_65_verify(challenge, sizeof(challenge) - 1, signature.data(), size, record.public_key.data()) != OQS_SUCCESS) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Falha de integridade na chave ML-DSA-65 do backup antigo.");
    }
    EncryptReal26Record(record, master_key, secret);
    if (!wallet.GetDatabase().MakeBatch()->Write(MLDSA65_KEY, record)) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível migrar o registro da chave ML-DSA-65.");
    }
}

Mldsa65Record GenerateReal26Record(const CKeyingMaterial& key)
{
    Mldsa65Record record;
    record.public_key.resize(OQS_SIG_ml_dsa_65_length_public_key);
    CKeyingMaterial secret(MLDSA65_SECRET_SIZE);
    if (key.empty() || OQS_SIG_ml_dsa_65_keypair(record.public_key.data(), secret.data()) != OQS_SUCCESS) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Falha ao gerar a chave ML-DSA-65.");
    }
    EncryptReal26Record(record, key, secret);
    return record;
}

Mldsa65Record DeriveReal26Record(const CKeyingMaterial& master, const CKeyingMaterial& entropy,
                                 uint8_t branch, uint16_t index)
{
    static constexpr unsigned char domain[]{"REAL26/MLDSA65/AddressSeed/v1"};
    CKeyingMaterial input(domain, domain + sizeof(domain));
    input.insert(input.end(), {branch, 0, 0, static_cast<uint8_t>(index >> 8), static_cast<uint8_t>(index)});
    input.insert(input.end(), entropy.begin(), entropy.end());
    CKeyingMaterial seed(32);
    OQS_SHA3_shake256(seed.data(), seed.size(), input.data(), input.size());
    Mldsa65Record record;
    record.public_key.resize(OQS_SIG_ml_dsa_65_length_public_key);
    CKeyingMaterial secret(MLDSA65_SECRET_SIZE);
    if (PQCP_MLDSA_NATIVE_MLDSA65_C_keypair_internal(record.public_key.data(), secret.data(), seed.data()) != 0) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Falha ao derivar a chave ML-DSA-65.");
    }
    const uint8_t version = branch == 0 && index == 0 ? MLDSA65_DETERMINISTIC : MLDSA65_AUTHENTICATED;
    EncryptReal26Record(record, master, secret, version);
    return record;
}

struct SeedPoolIndex {
    uint16_t next{1};
    uint256 tag;
    uint8_t recovery{0};
    bool expanded{false};

    SERIALIZE_METHODS(SeedPoolIndex, obj)
    {
        uint8_t legacy_next{0};
        if constexpr (!ser_action.ForRead()) {
            if (!obj.expanded) legacy_next = obj.next;
        }
        READWRITE(legacy_next);
        if constexpr (ser_action.ForRead()) {
            obj.expanded = legacy_next == 0;
            obj.next = legacy_next;
        }
        if (obj.expanded) {
            READWRITE(obj.next, obj.tag, obj.recovery);
        } else {
            READWRITE(obj.tag);
            if constexpr (ser_action.ForRead()) {
                if (!s.empty()) READWRITE(obj.recovery);
            } else if (obj.recovery != 0) {
                READWRITE(obj.recovery);
            }
        }
        if constexpr (ser_action.ForRead()) {
            if ((obj.expanded && obj.recovery == 0) || obj.recovery > 2 || !s.empty()) {
                throw std::ios_base::failure("Estado de recuperação REAL-26 inválido.");
            }
        }
    }

    uint16_t Capacity() const { return expanded ? SEED_RECEIVE_COUNT : LEGACY_SEED_RECEIVE_COUNT; }
    bool RecoveryPending() const { return recovery == 2 || (recovery == 0 && next == Capacity()); }
};

uint256 SeedPoolTag(const CKeyingMaterial& master, const Mldsa65Record& primary, const SeedPoolIndex& pool)
{
    static constexpr unsigned char legacy_domain[]{"REAL-26 ML-DSA-65 receiving index v1"};
    static constexpr unsigned char expanded_domain[]{"REAL-26 ML-DSA-65 receiving index v2"};
    const unsigned char next[]{static_cast<uint8_t>(pool.next), static_cast<uint8_t>(pool.next >> 8)};
    uint256 tag;
    CHMAC_SHA256 hmac(master.data(), master.size());
    hmac.Write(pool.expanded ? expanded_domain : legacy_domain, sizeof(legacy_domain) - 1)
        .Write(primary.public_key.data(), primary.public_key.size()).Write(next, pool.expanded ? 2 : 1);
    if (pool.recovery != 0) hmac.Write(&pool.recovery, 1);
    hmac.Finalize(tag.begin());
    return tag;
}

std::string RegisterReal26Address(CWallet& wallet, const Mldsa65Record& record) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet)
{
    const std::string address = EncodeDestination(WitnessUnknown{2, Mldsa65Program(record)});
    FlatSigningProvider provider;
    std::string error;
    auto parsed = Parse("addr(" + address + ")", provider, error);
    if (parsed.size() != 1) throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível interpretar o endereço ML-DSA-65.");
    WalletDescriptor descriptor{std::move(parsed.front()), static_cast<uint64_t>(GetTime()), 0, 1, 0};
    if (!wallet.GetDescriptorScriptPubKeyMan(descriptor) &&
        !wallet.AddWalletDescriptor(descriptor, provider, "REAL-26 ML-DSA-65", /*internal=*/false)) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível registrar o endereço ML-DSA-65 na carteira.");
    }
    return address;
}

std::string StoreExtraRecord(CWallet& wallet, std::vector<Mldsa65ExtraRecord>& records,
                             const CKeyingMaterial& master) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet)
{
    // Reserve uma chave exclusiva de troco antes de emitir o primeiro endereço adicional.
    if (records.empty()) records.push_back({GenerateReal26Record(master)});
    records.push_back({GenerateReal26Record(master)});
    const Mldsa65ExtraStore store{records, ExtraRecordsTag(records, master)};
    if (!wallet.GetDatabase().MakeBatch()->Write(MLDSA65_EXTRA_KEYS, store)) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível persistir o novo endereço ML-DSA-65.");
    }
    RegisterReal26Address(wallet, records.front().record);
    return RegisterReal26Address(wallet, records.back().record);
}

Mldsa65Record LoadOrCreate(CWallet& wallet) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet)
{
    auto batch = wallet.GetDatabase().MakeBatch();
    Mldsa65Record record;
    if (batch->Read(MLDSA65_KEY, record)) return record;
    if (batch->Exists(MLDSA65_KEY)) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Registro da chave ML-DSA-65 inválido.");
    }

    if (batch->Exists(MLDSA65_SEED_POOL) || Params().GetConsensus().hashGenesisBlock == REAL26_TEST_ASERT_GENESIS) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Chave principal ausente. Recupere a carteira com as 24 palavras.");
    }
    EnsureWalletIsUnlocked(wallet);
    if (!wallet.WithEncryptionKey([&](const CKeyingMaterial& key) {
            if (key.empty()) return false;
            record = GenerateReal26Record(key);
            return true;
        }) || !batch->Write(MLDSA65_KEY, record, /*fOverwrite=*/false)) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível gerar e persistir a chave ML-DSA-65.");
    }
    return record;
}

void WithReal26Passphrase(CWallet& wallet, const UniValue& parameter,
                         const std::function<void(const CKeyingMaterial&)>& use_key)
{
    const std::string& value = parameter.get_str();
    if (value.empty() || value.find('\0') != std::string::npos) {
        throw JSONRPCError(RPC_INVALID_PARAMETER, "Informe uma senha válida.");
    }
    const SecureString passphrase(value.begin(), value.end());
    if (!wallet.WithPassphraseKey(passphrase, use_key)) {
        throw JSONRPCError(RPC_WALLET_PASSPHRASE_INCORRECT, "A senha da carteira está incorreta.");
    }
}

UniValue SendReal26(CWallet& wallet, std::vector<CTxOut> outputs, CAmount fee, const UniValue& passphrase)
{
    CAmount amount{0};
    for (const auto& output : outputs) {
        if (output.nValue <= 0 || !MoneyRange(amount + output.nValue)) {
            throw JSONRPCError(RPC_INVALID_PARAMETER, "Valor de pagamento inválido.");
        }
        amount += output.nValue;
    }
    if (amount == 0 || fee <= 0 || !MoneyRange(amount + fee) || fee > wallet.m_default_max_tx_fee) {
        throw JSONRPCError(RPC_INVALID_PARAMETER, "Valor ou taxa inválidos.");
    }
    wallet.BlockUntilSyncedToCurrentChain();
    LOCK(wallet.cs_wallet);
    CMutableTransaction tx;
    CheckWallet(wallet);
    if (passphrase.isNull()) EnsureWalletIsUnlocked(wallet);
    Mldsa65Record record;
    if (!wallet.GetDatabase().MakeBatch()->Read(MLDSA65_KEY, record)) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Gere um endereço ML-DSA-65 na carteira primeiro.");
    }
    CKeyingMaterial master;
    const auto load_master = [&](const CKeyingMaterial& key) { master = key; };
    if (passphrase.isNull()) {
        wallet.WithEncryptionKey([&](const CKeyingMaterial& key) { load_master(key); return true; });
    } else {
        WithReal26Passphrase(wallet, passphrase, load_master);
    }
    if (master.empty()) throw JSONRPCError(RPC_WALLET_ERROR, "Chave de criptografia da carteira indisponível.");
    auto records = ReadExtraRecords(wallet, &master);
    const CScript origin = GetScriptForDestination(WitnessUnknown{2, Mldsa65Program(record)});
    std::map<CScript, size_t> key_indexes{{origin, 0}};
    for (size_t i = 0; i < records.size(); ++i) {
        key_indexes.emplace(GetScriptForDestination(WitnessUnknown{2, Mldsa65Program(records[i].record)}), i + 1);
    }
    std::vector<std::pair<COutPoint, CTxOut>> coins;
    for (const auto& [id, entry] : wallet.mapWallet) {
        if (wallet.GetTxDepthInMainChain(entry) <= 0 || wallet.GetTxBlocksToMaturity(entry) > 0) continue;
        const auto current = entry.GetTx();
        for (uint32_t i = 0; i < current->vout.size(); ++i) {
            const COutPoint outpoint{id, i};
            const auto& output = current->vout[i];
            if (key_indexes.contains(output.scriptPubKey) && !wallet.IsSpent(outpoint) && !wallet.IsLockedCoin(outpoint)) {
                coins.emplace_back(outpoint, output);
            }
        }
    }
    std::ranges::sort(coins, [](const auto& a, const auto& b) {
        if (a.second.nValue != b.second.nValue) return a.second.nValue > b.second.nValue;
        return a.first < b.first;
    });
    std::vector<CTxOut> prevouts;
    CAmount total{0};
    for (const auto& [outpoint, output] : coins) {
        tx.vin.emplace_back(outpoint);
        prevouts.push_back(output);
        total += output.nValue;
        if (total >= amount + fee) break;
    }
    if (total < amount + fee) throw JSONRPCError(RPC_WALLET_INSUFFICIENT_FUNDS, "Saldo ML-DSA-65 confirmado e maduro insuficiente.");
    tx.vout = std::move(outputs);
    const CAmount change = total - amount - fee;
    auto sign = [&]() EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet) {
        if (change > 0) {
            CScript change_script = origin;
            if (!records.empty()) {
                CKeyingMaterial change_secret;
                UnlockReal26Record(wallet, records.front().record, master, change_secret);
                const auto address = RegisterReal26Address(wallet, records.front().record);
                change_script = GetScriptForDestination(DecodeDestination(address));
            }
            tx.vout.emplace_back(change, std::move(change_script));
        }
        constexpr size_t witness_weight{1 + 3 + OQS_SIG_ml_dsa_65_length_signature +
                                        3 + OQS_SIG_ml_dsa_65_length_public_key};
        if (GetSerializeSize(TX_NO_WITNESS(tx)) * 4 + 2 + tx.vin.size() * witness_weight > MAX_STANDARD_TX_WEIGHT) {
            throw JSONRPCError(RPC_WALLET_ERROR, "O gasto ML-DSA-65 excede o peso padrão de uma transação.");
        }
        std::map<size_t, CKeyingMaterial> secrets;
        PrecomputedTransactionData data;
        data.Init(tx, std::move(prevouts), /*force=*/true);
        for (unsigned int i = 0; i < tx.vin.size(); ++i) {
            const size_t index = key_indexes.at(data.m_spent_outputs[i].scriptPubKey);
            auto& current = index == 0 ? record : records[index - 1].record;
            auto [iterator, inserted] = secrets.try_emplace(index);
            if (inserted) UnlockReal26Record(wallet, current, master, iterator->second);
            if (!SignReal26Mldsa65Input(tx, i, data, current.public_key, iterator->second, Params().GetConsensus().hashGenesisBlock)) {
                throw JSONRPCError(RPC_WALLET_ERROR, "Falha ao assinar o gasto ML-DSA-65.");
            }
        }
    };
    sign();

    const auto signed_tx = MakeTransactionRef(std::move(tx));
    std::string error;
    if (!wallet.chain().broadcastTransaction(signed_tx, wallet.m_default_max_tx_fee,
            node::TxBroadcast::MEMPOOL_AND_BROADCAST_TO_ALL, error)) {
        throw JSONRPCError(RPC_WALLET_ERROR, error);
    }
    // O envio ao mempool não aguarda notificações. Registre o gasto antes
    // de liberar o lock para que o próximo envio não selecione as mesmas entradas.
    wallet.transactionAddedToMempool(signed_tx);
    return signed_tx->GetHash().ToString();
}
} // namespace

RPCMethod getreal26address()
{
    return RPCMethod{"getreal26address",
        "Retorna o endereço principal ou gera um endereço de recebimento adicional mediante senha.",
        {{"passphrase", RPCArg::Type::STR, RPCArg::Optional::OMITTED, "Senha para gerar um novo endereço."}},
        RPCResult{RPCResult::Type::STR, "endereco", "Endereço ML-DSA-65 de desenvolvimento."},
        RPCExamples{HelpExampleCli("getreal26address", "")},
        [](const RPCMethod&, const JSONRPCRequest& request) -> UniValue {
            auto wallet = GetWalletForJSONRPCRequest(request);
            if (!wallet) return UniValue::VNULL;
            LOCK(wallet->cs_wallet);
            CheckWallet(*wallet);
            if (!request.params[0].isNull()) {
                std::string address;
                WithReal26Passphrase(*wallet, request.params[0], [&](const CKeyingMaterial& key) EXCLUSIVE_LOCKS_REQUIRED(wallet->cs_wallet) {
                    auto records = ReadExtraRecords(*wallet, &key);
                    auto batch = wallet->GetDatabase().MakeBatch();
                    const bool has_seed_pool = batch->Exists(MLDSA65_SEED_POOL);
                    if (!has_seed_pool && Params().GetConsensus().hashGenesisBlock == REAL26_TEST_ASERT_GENESIS) {
                        throw JSONRPCError(RPC_WALLET_ERROR, "Índice de endereços ausente. Recupere a carteira com as 24 palavras.");
                    }
                    Mldsa65Record primary;
                    if (!batch->Read(MLDSA65_KEY, primary)) {
                        if (!records.empty() || batch->Exists(MLDSA65_KEY)) {
                            throw JSONRPCError(RPC_WALLET_ERROR, "Registro da chave principal ML-DSA-65 inválido.");
                        }
                        if (has_seed_pool) {
                            throw JSONRPCError(RPC_WALLET_ERROR, "Chave principal ausente. Recupere a carteira com as 24 palavras.");
                        }
                        primary = GenerateReal26Record(key);
                        if (!batch->Write(MLDSA65_KEY, primary, /*fOverwrite=*/false)) {
                            throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível persistir a chave principal ML-DSA-65.");
                        }
                    }
                    if (has_seed_pool) {
                        SeedPoolIndex pool;
                        if (!batch->Read(MLDSA65_SEED_POOL, pool) || pool.next == 0 ||
                            pool.next > pool.Capacity() || records.size() != pool.Capacity()) {
                            throw JSONRPCError(RPC_WALLET_ERROR, "Lista determinística ML-DSA-65 inválida.");
                        }
                        const uint256 expected = SeedPoolTag(key, primary, pool);
                        if (!TimingResistantEqual(std::span{std::as_const(pool.tag).begin(), pool.tag.size()},
                                                  std::span{expected.begin(), expected.size()})) {
                            throw JSONRPCError(RPC_WALLET_ERROR, "Falha de integridade no índice de recebimento.");
                        }
                        // A versão da chave principal faz parte da derivação da chave de cifragem.
                        // Migre carteiras v3 antigas apenas depois de validar o índice existente.
                        CKeyingMaterial secret;
                        UnlockReal26Record(*wallet, primary, key, secret);
                        if (primary.version != MLDSA65_DETERMINISTIC) {
                            EncryptReal26Record(primary, key, secret, MLDSA65_DETERMINISTIC);
                            if (!batch->Write(MLDSA65_KEY, primary)) {
                                throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível autenticar o formato da carteira.");
                            }
                        }
                        if (pool.next == pool.Capacity()) {
                            throw JSONRPCError(RPC_WALLET_ERROR, "Todos os endereços deste formato já foram emitidos.");
                        }
                        address = RegisterReal26Address(*wallet, records[pool.next].record);
                        ++pool.next;
                        pool.tag = SeedPoolTag(key, primary, pool);
                        if (!batch->Write(MLDSA65_SEED_POOL, pool)) {
                            throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível persistir o índice de recebimento.");
                        }
                    } else {
                        CKeyingMaterial secret;
                        UnlockReal26Record(*wallet, primary, key, secret);
                        if (primary.version == MLDSA65_DETERMINISTIC) {
                            throw JSONRPCError(RPC_WALLET_ERROR, "Índice de endereços ausente. Recupere a carteira com as 24 palavras.");
                        }
                        RegisterReal26Address(*wallet, primary);
                        address = StoreExtraRecord(*wallet, records, key);
                    }
                });
                return address;
            }
            return RegisterReal26Address(*wallet, LoadOrCreate(*wallet));
        }};
}

RPCMethod initreal26seed()
{
    return RPCMethod{"initreal26seed", "Inicializa o formato determinístico REAL-26 v1 em uma carteira vazia.",
        {
            {"entropy", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "Entropia de 32 bytes obtida da frase."},
            {"passphrase", RPCArg::Type::STR, RPCArg::Optional::NO, "Senha local da carteira."},
            {"restore", RPCArg::Type::BOOL, RPCArg::Default{false}, "Recupera os endereços já emitidos."},
        },
        RPCResult{RPCResult::Type::STR, "endereco", "Endereço principal da carteira."},
        RPCExamples{""},
        [](const RPCMethod&, const JSONRPCRequest& request) -> UniValue {
            auto wallet = GetWalletForJSONRPCRequest(request);
            if (!wallet) return UniValue::VNULL;
            LOCK(wallet->cs_wallet);
            CheckWallet(*wallet);
            const auto& input = request.params[0].get_str();
            if (input.size() != 64 || !IsHex(input)) {
                throw JSONRPCError(RPC_INVALID_PARAMETER, "Informe 32 bytes de entropia.");
            }
            auto raw = ParseHex(input);
            const CKeyingMaterial entropy(raw.begin(), raw.end());
            memory_cleanse(raw.data(), raw.size());
            const bool restore = !request.params[2].isNull() && request.params[2].get_bool();
            std::string result;
            WithReal26Passphrase(*wallet, request.params[1], [&](const CKeyingMaterial& master) EXCLUSIVE_LOCKS_REQUIRED(wallet->cs_wallet) {
                auto batch = wallet->GetDatabase().MakeBatch();
                if (batch->Exists(MLDSA65_KEY) || batch->Exists(MLDSA65_EXTRA_KEYS) || batch->Exists(MLDSA65_SEED_POOL)) {
                    throw JSONRPCError(RPC_WALLET_ERROR, "A recuperação por frase exige uma carteira nova.");
                }
                const auto primary = DeriveReal26Record(master, entropy, 0, 0);
                std::vector<Mldsa65ExtraRecord> records{{DeriveReal26Record(master, entropy, 1, 0)}};
                for (uint16_t i = 1; i < SEED_RECEIVE_COUNT; ++i) {
                    records.push_back({DeriveReal26Record(master, entropy, 0, i)});
                }
                SeedPoolIndex pool;
                pool.expanded = true;
                if (restore) pool.next = pool.Capacity();
                // A carteira fica pendente até concluir o registro dos endereços.
                pool.recovery = 2;
                pool.tag = SeedPoolTag(master, primary, pool);
                const Mldsa65ExtraStore store{records, ExtraRecordsTag(records, master)};
                if (!batch->TxnBegin()) {
                    throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível iniciar a gravação da carteira.");
                }
                if (!batch->Write(MLDSA65_KEY, primary, false) || !batch->Write(MLDSA65_EXTRA_KEYS, store, false) ||
                    !batch->Write(MLDSA65_SEED_POOL, pool, false) || !batch->TxnCommit()) {
                    batch->TxnAbort();
                    throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível inicializar a carteira determinística.");
                }
                // Só publique os descritores depois de persistir as chaves.
                for (const auto& entry : records) RegisterReal26Address(*wallet, entry.record);
                result = RegisterReal26Address(*wallet, primary);
                if (!restore) {
                    pool.recovery = 1;
                    pool.tag = SeedPoolTag(master, primary, pool);
                    if (!batch->Write(MLDSA65_SEED_POOL, pool)) {
                        throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível registrar a conclusão da recuperação.");
                    }
                }
            });
            return result;
        }};
}

RPCMethod getreal26recoverystate()
{
    return RPCMethod{"getreal26recoverystate", "Informa a etapa de recuperação REAL-26.",
        {}, RPCResult{RPCResult::Type::STR, "etapa", "frase, busca ou concluida."}, RPCExamples{""},
        [](const RPCMethod&, const JSONRPCRequest& request) -> UniValue {
            auto wallet = GetWalletForJSONRPCRequest(request);
            if (!wallet) return UniValue::VNULL;
            LOCK(wallet->cs_wallet);
            CheckWallet(*wallet);
            auto batch = wallet->GetDatabase().MakeBatch();
            SeedPoolIndex pool;
            if (batch->Exists(MLDSA65_SEED_POOL)) {
                if (!batch->Read(MLDSA65_SEED_POOL, pool) || pool.next == 0 || pool.next > pool.Capacity() ||
                    !batch->Exists(MLDSA65_KEY) || !batch->Exists(MLDSA65_EXTRA_KEYS)) {
                    throw JSONRPCError(RPC_WALLET_ERROR, "Estado de recuperação REAL-26 inválido.");
                }
                return pool.RecoveryPending() ? "busca" : "concluida";
            }
            if (batch->Exists(MLDSA65_KEY) || batch->Exists(MLDSA65_EXTRA_KEYS)) return "concluida";
            return "frase";
        }};
}

void FinalizeReal26Recovery(CWallet& wallet, const uint256& scanned_tip)
{
    LOCK(wallet.cs_wallet);
    auto batch = wallet.GetDatabase().MakeBatch();
    if (!batch->Exists(MLDSA65_SEED_POOL)) return;

    SeedPoolIndex pool;
    Mldsa65Record primary;
    if (!batch->Read(MLDSA65_SEED_POOL, pool) || pool.next == 0 || pool.next > pool.Capacity() ||
        !batch->Read(MLDSA65_KEY, primary)) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Estado de recuperação REAL-26 inválido.");
    }
    if (!pool.RecoveryPending()) return;
    bool active{false};
    if (scanned_tip != wallet.GetLastBlockHash() ||
        !wallet.chain().findBlock(scanned_tip, interfaces::FoundBlock().inActiveChain(active)) || !active) {
        throw JSONRPCError(RPC_WALLET_ERROR, "A cadeia mudou durante a recuperação. Abra a mesma carteira para tentar novamente.");
    }
    if (Params().GetConsensus().hashGenesisBlock == REAL26_TEST_ASERT_GENESIS && wallet.chain().isInitialBlockDownload()) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Aguarde a sincronização da testnet antes de recuperar o saldo.");
    }
    if (!wallet.WithEncryptionKey([&](const CKeyingMaterial& master) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet) {
            const uint256 esperado = SeedPoolTag(master, primary, pool);
            if (!TimingResistantEqual(std::span{std::as_const(pool.tag).begin(), pool.tag.size()},
                                      std::span{esperado.begin(), esperado.size()})) {
                throw JSONRPCError(RPC_WALLET_ERROR, "Falha de integridade no índice de recebimento.");
            }
            const auto has_address = [&](const Mldsa65Record& record) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet) {
                return wallet.IsMine(GetScriptForDestination(WitnessUnknown{2, Mldsa65Program(record)}));
            };
            const auto records = ReadExtraRecords(wallet, &master);
            if (records.size() != pool.Capacity() || !has_address(primary) ||
                !std::ranges::all_of(records, [&](const auto& entry) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet) {
                    return has_address(entry.record);
                })) {
                throw JSONRPCError(RPC_WALLET_ERROR, "Registro de endereços incompleto. Abra a mesma carteira para retomar.");
            }
            pool.recovery = 1;
            pool.tag = SeedPoolTag(master, primary, pool);
            return batch->Write(MLDSA65_SEED_POOL, pool);
        })) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Não foi possível registrar a conclusão da recuperação.");
    }
}

RPCMethod listreal26addresses()
{
    return RPCMethod{"listreal26addresses", "Lista os endereços ML-DSA-65 de recebimento e troco.",
        {}, RPCResult{RPCResult::Type::ARR, "", "", {{RPCResult::Type::STR, "endereco", "Endereço da carteira."}}},
        RPCExamples{HelpExampleCli("listreal26addresses", "")},
        [](const RPCMethod&, const JSONRPCRequest& request) -> UniValue {
            auto wallet = GetWalletForJSONRPCRequest(request);
            if (!wallet) return UniValue::VNULL;
            LOCK(wallet->cs_wallet);
            CheckWallet(*wallet);
            UniValue addresses(UniValue::VARR);
            Mldsa65Record primary;
            if (wallet->GetDatabase().MakeBatch()->Read(MLDSA65_KEY, primary)) {
                addresses.push_back(EncodeDestination(WitnessUnknown{2, Mldsa65Program(primary)}));
            }
            for (const auto& entry : ReadExtraRecords(*wallet)) {
                addresses.push_back(EncodeDestination(WitnessUnknown{2, Mldsa65Program(entry.record)}));
            }
            return addresses;
        }};
}

RPCMethod sendreal26()
{
    return RPCMethod{"sendreal26",
        "Seleciona moedas ML-DSA-65 confirmadas, assina e envia na rede REAL-26.",
        {
            {"address", RPCArg::Type::STR, RPCArg::Optional::NO, "Endereço de destino."},
            {"amount", RPCArg::Type::AMOUNT, RPCArg::Optional::NO, "Valor em moedas."},
            {"fee", RPCArg::Type::AMOUNT, RPCArg::Optional::NO, "Taxa total em moedas."},
            {"passphrase", RPCArg::Type::STR, RPCArg::Optional::OMITTED, "Autoriza somente este pagamento, sem desbloquear a carteira."},
        },
        RPCResult{RPCResult::Type::STR_HEX, "txid", "Identificador do pagamento."},
        RPCExamples{HelpExampleCli("sendreal26", "ENDERECO 1.0 0.0001")},
        [](const RPCMethod&, const JSONRPCRequest& request) -> UniValue {
            auto wallet = GetWalletForJSONRPCRequest(request);
            if (!wallet) return UniValue::VNULL;
            const auto destination = DecodeDestination(request.params[0].get_str());
            const auto script = GetScriptForDestination(destination);
            if (!IsReal26Mldsa65Script(script)) {
                throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "O pagamento exige endereços ML-DSA-65.");
            }
            const CAmount amount = AmountFromValue(request.params[1]);
            const CAmount fee = AmountFromValue(request.params[2]);
            return SendReal26(*wallet, {CTxOut{amount, script}}, fee, request.params[3]);
        }};
}
RPCMethod sendreal26many()
{
    return RPCMethod{"sendreal26many",
        "Paga vários endereços ML-DSA-65 em uma transação da rede REAL-26.",
        {
            {"amounts", RPCArg::Type::OBJ_USER_KEYS, RPCArg::Optional::NO, "Endereços e valores.",
                {
                    {"address", RPCArg::Type::AMOUNT, RPCArg::Optional::NO, "Endereço como chave e valor em moedas."},
                }},
            {"fee", RPCArg::Type::AMOUNT, RPCArg::Optional::NO, "Taxa total em moedas."},
            {"passphrase", RPCArg::Type::STR, RPCArg::Optional::OMITTED, "Autoriza somente este lote, sem desbloquear a carteira."},
        },
        RPCResult{RPCResult::Type::STR_HEX, "txid", "Identificador da transação."},
        RPCExamples{HelpExampleCli("sendreal26many", "'{\"ENDERECO1\":1.0,\"ENDERECO2\":2.0}' 0.0001")},
        [](const RPCMethod&, const JSONRPCRequest& request) -> UniValue {
            auto wallet = GetWalletForJSONRPCRequest(request);
            if (!wallet) return UniValue::VNULL;
            const auto& amounts = request.params[0].get_obj();
            const auto& keys = amounts.getKeys();
            const auto& values = amounts.getValues();
            std::set<CScript> used;
            std::vector<CTxOut> outputs;
            for (size_t i = 0; i < keys.size(); ++i) {
                const auto destination = DecodeDestination(keys[i]);
                const auto script = GetScriptForDestination(destination);
                if (!IsReal26Mldsa65Script(script)) {
                    throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "O lote exige endereços ML-DSA-65.");
                }
                if (!used.insert(script).second) {
                    throw JSONRPCError(RPC_INVALID_PARAMETER, "Endereço duplicado no lote.");
                }
                outputs.emplace_back(AmountFromValue(values[i]), script);
            }
            return SendReal26(*wallet, std::move(outputs), AmountFromValue(request.params[1]), request.params[2]);
        }};
}

RPCMethod verifyreal26passphrase()
{
    return RPCMethod{"verifyreal26passphrase", "Valida a senha sem desbloquear a carteira REAL-26.",
        {{"passphrase", RPCArg::Type::STR, RPCArg::Optional::NO, "Senha da carteira."}},
        RPCResult{RPCResult::Type::BOOL, "valid", "Verdadeiro quando a senha está correta."},
        RPCExamples{""},
        [](const RPCMethod&, const JSONRPCRequest& request) -> UniValue {
            auto wallet = GetWalletForJSONRPCRequest(request);
            if (!wallet) return UniValue::VNULL;
            LOCK(wallet->cs_wallet);
            CheckWallet(*wallet);
            WithReal26Passphrase(*wallet, request.params[0], [&](const CKeyingMaterial& key) {
                Mldsa65Record record;
                auto batch = wallet->GetDatabase().MakeBatch();
                if (batch->Read(MLDSA65_KEY, record)) {
                    CKeyingMaterial secret;
                    UnlockReal26Record(*wallet, record, key, secret);
                } else if (batch->Exists(MLDSA65_KEY)) {
                    throw JSONRPCError(RPC_WALLET_ERROR, "Registro da chave ML-DSA-65 inválido.");
                }
                const bool deterministic = batch->Exists(MLDSA65_SEED_POOL);
                SeedPoolIndex pool;
                if (deterministic) {
                    if (record.public_key.empty() || !batch->Read(MLDSA65_SEED_POOL, pool) ||
                        pool.next == 0 || pool.next > pool.Capacity() || !batch->Exists(MLDSA65_EXTRA_KEYS)) {
                        throw JSONRPCError(RPC_WALLET_ERROR, "Estado de recuperação REAL-26 inválido.");
                    }
                    const uint256 esperado = SeedPoolTag(key, record, pool);
                    if (!TimingResistantEqual(std::span{std::as_const(pool.tag).begin(), pool.tag.size()},
                                              std::span{esperado.begin(), esperado.size()})) {
                        throw JSONRPCError(RPC_WALLET_ERROR, "Falha de integridade no índice de recebimento.");
                    }
                }
                auto records = ReadExtraRecords(*wallet, &key);
                for (auto& entry : records) {
                    CKeyingMaterial secret;
                    UnlockReal26Record(*wallet, entry.record, key, secret);
                }
                if (deterministic) {
                    if (records.size() != pool.Capacity()) {
                        throw JSONRPCError(RPC_WALLET_ERROR, "Estado de recuperação REAL-26 inválido.");
                    }
                    for (const auto& entry : records) RegisterReal26Address(*wallet, entry.record);
                    RegisterReal26Address(*wallet, record);
                }
            });
            return true;
        }};
}
} // namespace wallet
