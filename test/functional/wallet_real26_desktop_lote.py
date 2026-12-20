#!/usr/bin/env python3
# Distribuído sob a licença MIT. Consulte COPYING.
"""Exercita o envio em lote da carteira desktop com fundos de regtest."""

from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from test_framework.segwit_addr import encode_segwit_address
from test_framework.test_framework import BitcoinTestFramework, SkipTest
from test_framework.util import append_config, assert_equal, assert_raises


class PagamentosLote(BitcoinTestFramework):
    def set_test_params(self):
        self.num_nodes = 2
        self.setup_clean_chain = True

    def skip_test_if_missing_module(self):
        self.skip_if_no_wallet()
        if not self.config["components"].getboolean("REAL26_EXPERIMENTAL_MLDSA65", fallback=False):
            raise SkipTest("A compilação não inclui ML-DSA-65.")

    def setup_network(self):
        self.add_nodes(self.num_nodes)
        for node in self.nodes:
            node.chain = "real26mldsa-pq"
            append_config(node.datadir_path, ["real26dev=1"])
        self.start_nodes()
        self.connect_nodes(1, 0)

    def run_test(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "carteira-desktop"))
        from no_real26 import ErroNo, NoReal26, SenhaIncorreta  # type: ignore[import-not-found]

        minerador, par = self.nodes
        genese = "26df5874074ef2b195f095a7f38d13db0dbf22e11b4ab1b22d881303fc408905"
        assert_equal(minerador.getblockhash(0), genese)
        senha = "senha exclusiva para regtest"
        nome = "lote-desktop"
        minerador.createwallet(nome, passphrase=senha)
        wallet = minerador.get_wallet_rpc(nome)
        origem = wallet.getreal26address(senha)

        no = NoReal26.__new__(NoReal26)
        no.nativo = True
        ambiente = self.config["environment"]
        no.cli = str(Path(ambiente["BUILDDIR"]) / "bin" / ("bitcoin-cli" + ambiente["EXEEXT"]))
        no.opcoes = ("-regtest", "-real26dev", f"-datadir={minerador.datadir_path}")
        no.genese = genese
        no.prefixo_destino = "r26pq1z"
        no.carteira = nome
        self.generatetoaddress(minerador, 3, origem)
        maturacao = encode_segwit_address("r26pq", 2, bytes(32))
        self.generatetoaddress(minerador, 100, maturacao)

        with patch.object(subprocess, "CREATE_NO_WINDOW", 0, create=True):
            destinos = [encode_segwit_address("r26pq", 2, sha256(str(i).encode()).digest()) for i in range(4)]
            assert_raises(ErroNo, no.estimar_taxa_lote, [])
            assert_raises(ErroNo, no.estimar_taxa_lote, [(destinos[0], "1"), (destinos[0], "1")])
            assert_raises(ErroNo, no.estimar_taxa_lote, [(destinos[0], "0"), (destinos[1], "1")])
            assert_raises(ErroNo, no.estimar_taxa_lote, [(origem, "10000"), (destinos[0], "10000")])
            casos = [
                ([(destinos[0], "1,25"), (destinos[1], "2")], 1),
                ([(destinos[2], "27"), (destinos[3], "26")], 2),
            ]
            for pagamentos, entradas in casos:
                lote, taxa = no.estimar_taxa_lote(pagamentos)
                assert Decimal(taxa) > 0
                assert_raises(SenhaIncorreta, no.enviar_lote, lote.items(), taxa, "senha errada")
                assert_equal(par.getrawmempool(), [])
                assert_equal(minerador.getrawmempool(), [])
                txid, _ = no.enviar_lote(lote.items(), taxa, senha)
                self.sync_mempools()
                assert_equal(wallet.getwalletinfo()["unlocked_until"], 0)
                assert_equal(minerador.getmempoolentry(txid)["fees"]["base"], Decimal(taxa))
                [bloco] = self.generatetoaddress(minerador, 1, maturacao)
                tx = next(tx for tx in par.getblock(bloco, 2)["tx"] if tx["txid"] == txid)
                assert_equal(len(tx["vin"]), entradas)
                assert_equal(len(tx["vout"]), 3)
                for entrada in tx["vin"]:
                    assert_equal(len(bytes.fromhex(entrada["txinwitness"][0])), 3309)
                assert_equal({saida["scriptPubKey"]["address"]: saida["value"] for saida in tx["vout"][:2]},
                             {destino: Decimal(valor) for destino, valor in lote.items()})
                self.log.info("Lote confirmado com %s entradas, 2 destinatários, troco, %s bytes e peso %s.",
                              entradas, tx["size"], tx["weight"])


if __name__ == "__main__":
    PagamentosLote(__file__).main()
