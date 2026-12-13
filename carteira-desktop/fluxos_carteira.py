# Distribuído sob a licença MIT. Consulte COPYING.
"""Fluxos da carteira para abertura, pagamentos e recuperação."""

from decimal import Decimal
import tkinter as tk

from dialogos import SeletorCarteira
from no_real26 import EnderecosEsgotados, FraseNecessaria, MINIMO_SENHA_NOVA, SenhaIncorreta
from recuperacao import decodificar, gerar_frase
from tema import DOURADO, ERRO, FONTE, FUNDO, PAINEL, SUAVE, TEXTO, VERDE


ITENS_HISTORICO = 50


class FluxosCarteira:
    def criar(self):
        self.criar_com_frase()

    def recuperar_frase(self):
        self.criar_com_frase(recuperar=True)

    def criar_com_frase(self, recuperar=False):
        nome = self.pedir(self.t("Criar carteira"), self.t("Nome da nova carteira"))
        if not nome:
            return
        senha = self.pedir(
            self.t("Criar carteira"),
            self.t("Senha da nova carteira (mínimo de {0} caracteres)", MINIMO_SENHA_NOVA),
            show="●",
        )
        if not senha:
            return
        if len(senha.strip()) < MINIMO_SENHA_NOVA:
            self.aviso(
                self.t("Senha muito curta"),
                self.t(
                    "Use pelo menos {0} caracteres. Uma frase longa e exclusiva é mais fácil de guardar.",
                    MINIMO_SENHA_NOVA,
                ),
                cor=ERRO,
            )
            return
        confirmacao = self.pedir(self.t("Criar carteira"), self.t("Repita a senha"), show="●")
        if senha != confirmacao:
            self.aviso(self.t("Senhas diferentes"), self.t("As senhas precisam coincidir."), cor=ERRO)
            return

        if recuperar:
            frase = self.pedir(self.t("Recuperar com 24 palavras"), self.t("Informe as 24 palavras"), show="●")
            if not frase:
                return
        else:
            frase = gerar_frase()
            blocos = frase.split()
            if not self.aviso(
                self.t("Frase de recuperação"),
                self.t("Guarde as 24 palavras na ordem exibida. Se copiar, cole apenas em um local seguro."),
                confirmar=self.t("Já guardei"),
                frase=frase,
            ):
                return
            confirmada = self.pedir(self.t("Frase de recuperação"), self.t("Repita as 24 palavras na ordem"), show="●")
            if not confirmada or confirmada.split() != blocos:
                self.aviso(self.t("Frase de recuperação"), self.t("As palavras não coincidem."), cor=ERRO)
                return
        try:
            entropia = decodificar(frase)
        except ValueError as erro:
            self.aviso(self.t("Frase de recuperação"), str(erro), cor=ERRO)
            return

        def criar():
            endereco = self.no.criar(senha, nome.strip(), entropia=entropia, recuperar=recuperar)
            return self.ler_estado(), endereco

        def criada(resultado):
            dados, endereco = resultado
            self.atualizar(dados)
            self.exibir_endereco(endereco)

        self.operacao(criar, criada)

    def abrir(self):
        def escolher(historico):
            nomes = [nome for nome, oculta in historico.items() if not oculta]
            if historico and not nomes:
                self.estado.config(text=self.t("Carteiras ocultas. Use a Zona de perigo para exibi-las."))
                return
            if not nomes:
                self.estado.config(text=self.t("Nenhuma carteira encontrada. Crie uma ou recupere com 24 palavras."))
                return
            nome = SeletorCarteira(self.janela, nomes, self.t).result
            if nome is not None:
                self.pedir_senha_para_abrir(nome)

        self.operacao(self.no.historico_carteiras, escolher)

    def zona_de_perigo(self):
        titulo = "Zona de perigo"

        def escolher(historico):
            if not historico:
                self.aviso(self.t(titulo), self.t("Nenhuma carteira encontrada. Crie uma ou recupere com 24 palavras."))
                return
            rotulos = {
                self.t("{0} (oculta)" if oculta else "{0} (visível)", nome): nome
                for nome, oculta in historico.items()
            }
            escolha = SeletorCarteira(
                self.janela, tuple(rotulos), self.t, titulo=titulo,
                mensagem=self.t("Escolha uma carteira para ocultar ou voltar a exibir na lista de abertura."),
            ).result
            if escolha is None:
                return
            nome = rotulos[escolha]
            ocultar = not historico[nome]
            if ocultar and not self.aviso(
                self.t(titulo),
                self.t("Ocultar {0} da lista de abertura? O arquivo e os fundos serão preservados.", nome),
                confirmar=self.t("Ocultar carteira"),
                cor=ERRO,
            ):
                return
            mensagem = "Carteira ocultada da lista." if ocultar else "Carteira visível na lista."
            self.operacao(
                lambda: self.no.alterar_historico(nome, ocultar),
                lambda _: self.estado.config(text=self.t(mensagem)),
                lambda _, erro: self.aviso(self.t(titulo), erro, cor=ERRO),
            )

        self.operacao(self.no.historico_carteiras, escolher)

    def pedir_senha_para_abrir(self, nome):
        senha = self.pedir(self.t("Abrir carteira"), self.t("Senha da carteira {0}", nome), show="●")
        if senha is None:
            return

        def falha(erro, mensagem):
            if isinstance(erro, FraseNecessaria):
                frase = self.pedir(self.t("Retomar recuperação"), self.t(str(erro)), show="●")
                if frase:
                    try:
                        entropia = decodificar(frase)
                    except ValueError as invalida:
                        self.aviso(self.t("Retomar recuperação"), str(invalida), cor=ERRO)
                    else:
                        self.operacao(
                            lambda: self.trocar_carteira(self.no.abrir, nome, senha, entropia), self.atualizar, falha
                        )
                return
            titulo = (
                self.t("Senha incorreta")
                if isinstance(erro, SenhaIncorreta)
                else self.t("Falha ao abrir a carteira")
            )
            self.aviso(titulo, mensagem, cor=ERRO)

        self.operacao(lambda: self.trocar_carteira(self.no.abrir, nome, senha), self.atualizar, falha)

    def sair(self):
        self.operacao(lambda: self.trocar_carteira(self.no.sair), self.atualizar)

    def trocar_carteira(self, acao, *argumentos):
        acao(*argumentos)
        return self.no.estado(ITENS_HISTORICO)

    def receber(self):
        senha = self.pedir(self.t("Receber REAL-26"), self.t("Senha da carteira"), show="●")
        if not senha:
            return

        def obter():
            try:
                return self.no.novo_endereco(senha), False
            except EnderecosEsgotados:
                return self.no.receber(), True

        def mostrar(resultado):
            endereco, reutilizado = resultado
            if reutilizado:
                self.aviso(
                    self.t("Receber REAL-26"),
                    self.t("A carteira usará o endereço principal. Não há novos endereços disponíveis."),
                )
            self.exibir_endereco(endereco)

        self.operacao(obter, mostrar)

    def exibir_endereco(self, endereco, atualizar=False):
        janela = tk.Toplevel(self.janela)
        janela.title(self.t("Receber REAL-26"))
        janela.configure(bg=PAINEL)
        janela.transient(self.janela)
        janela.grab_set()
        self.texto(janela, self.t("Endereço de recebimento"), tamanho=19, peso="bold").pack(
            anchor="w", padx=22, pady=(22, 10)
        )
        self.texto(janela, endereco, wraplength=530, justify="left").pack(anchor="w", padx=22)
        self.botao(
            janela, self.t("Copiar endereço"), lambda: (self.copiar(endereco), janela.destroy()), True
        ).pack(anchor="w", padx=22, pady=18)
        self.estado.config(text=self.t("Endereço de teste disponível."))
        if atualizar:
            self.operacao(self.ler_estado, self.atualizar)

    def enviar(self):
        formulario = tk.Toplevel(self.janela)
        formulario.title(self.t("Enviar REAL-26"))
        formulario.configure(bg=PAINEL)
        formulario.transient(self.janela)
        formulario.grab_set()
        formulario.after_idle(lambda: self.colorir_titulo(formulario) if formulario.winfo_exists() else None)
        self.texto(formulario, self.t("Enviar REAL-26"), tamanho=20, peso="bold").pack(
            anchor="w", padx=22, pady=(20, 8)
        )
        campos = []
        for titulo, inicial, oculta in (
            (self.t("Endereço do destinatário"), "", ""),
            (self.t("Valor"), "", ""),
            (self.t("Senha da carteira"), "", "●"),
        ):
            self.texto(formulario, titulo, cor=SUAVE).pack(anchor="w", padx=22, pady=(7, 2))
            campo = tk.Entry(
                formulario,
                width=58,
                bg=FUNDO,
                fg=TEXTO,
                insertbackground=TEXTO,
                relief="flat",
                font=(FONTE, 11),
                show=oculta,
            )
            campo.pack(fill="x", padx=22, ipady=5)
            campo.insert(0, inicial)
            campos.append(campo)

        def ocupado(sim):
            for widget in (*campos, botao, lote):
                widget.config(state="disabled" if sim else "normal")
            formulario.protocol("WM_DELETE_WINDOW", (lambda: None) if sim else formulario.destroy)

        def confirmar():
            endereco, valor, senha = (campo.get() for campo in campos)
            endereco, valor = endereco.strip(), valor.strip()
            ocupado(True)

            def cotacao(taxa):
                rede = self.t("Rede de teste compartilhada" if self.compartilhado else "Rede de teste isolada")
                detalhes = self.t(
                    "{0}\n\nValor  {1} REAL-26\nTaxa automática  {2} REAL-26\n\nDestino\n{3}",
                    rede,
                    valor,
                    self.moedas(taxa),
                    endereco,
                )
                if not self.aviso(
                    self.t("Confirmar envio de teste"), detalhes, pai=formulario, confirmar=self.t("Enviar")
                ):
                    ocupado(False)
                    return
                campos[-1].config(state="normal")
                campos[-1].delete(0, tk.END)
                campos[-1].config(state="disabled")
                self.operacao(lambda: self.no.enviar(endereco, valor, taxa, senha), enviado, falha)

            def falha_cotacao(_, mensagem):
                self.aviso(self.t("Falha ao calcular a taxa"), mensagem, pai=formulario, cor=ERRO)
                ocupado(False)

            self.operacao(lambda: self.no.estimar_taxa(endereco, valor), cotacao, falha_cotacao)

        def enviado(resultado):
            formulario.destroy()
            self.enviado(resultado)

        def falha(erro, mensagem):
            if isinstance(erro, SenhaIncorreta):
                self.aviso(self.t("Senha incorreta"), mensagem, pai=formulario, cor=ERRO)
                ocupado(False)
                campos[-1].focus_set()
            else:
                formulario.destroy()
                self.aviso(self.t("Falha no envio"), mensagem, cor=ERRO)

        botao = self.botao(formulario, self.t("Conferir envio"), confirmar, True)
        botao.pack(anchor="w", padx=22, pady=19)
        def abrir_lote():
            formulario.destroy()
            self.enviar_lote()

        lote = self.botao(formulario, self.t("Enviar em lote"), abrir_lote)
        lote.pack(anchor="w", padx=22, pady=(0, 16))
        campos[0].focus_set()

    def enviar_lote(self):
        formulario = tk.Toplevel(self.janela)
        formulario.title(self.t("Enviar em lote"))
        formulario.configure(bg=PAINEL)
        formulario.transient(self.janela)
        formulario.grab_set()
        formulario.after_idle(lambda: self.colorir_titulo(formulario) if formulario.winfo_exists() else None)
        self.texto(formulario, self.t("Enviar em lote"), tamanho=20, peso="bold").pack(
            anchor="w", padx=22, pady=(20, 8)
        )
        self.texto(formulario, self.t("Uma linha por pagamento: endereço e valor, separados por espaço."),
                   cor=SUAVE).pack(anchor="w", padx=22, pady=(0, 5))
        quadro = tk.Frame(formulario, bg=PAINEL)
        quadro.pack(fill="both", expand=True, padx=22)
        rolagem = tk.Scrollbar(quadro)
        rolagem.pack(side="right", fill="y")
        linhas = tk.Text(quadro, width=66, height=9, bg=FUNDO, fg=TEXTO,
                         insertbackground=TEXTO, relief="flat", wrap="word",
                         font=(FONTE, 11), yscrollcommand=rolagem.set)
        linhas.pack(side="left", fill="both", expand=True)
        rolagem.config(command=linhas.yview)
        self.texto(formulario, self.t("Senha da carteira"), cor=SUAVE).pack(
            anchor="w", padx=22, pady=(8, 2)
        )
        senha = tk.Entry(formulario, bg=FUNDO, fg=TEXTO, insertbackground=TEXTO,
                         relief="flat", font=(FONTE, 11), show="●")
        senha.pack(fill="x", padx=22, ipady=5)

        def ocupado(sim):
            for widget in (linhas, senha, botao):
                widget.config(state="disabled" if sim else "normal")
            formulario.protocol("WM_DELETE_WINDOW", (lambda: None) if sim else formulario.destroy)

        def falha(titulo, mensagem):
            ocupado(False)
            self.aviso(self.t(titulo), mensagem, pai=formulario, cor=ERRO)

        def enviado(resultado):
            formulario.destroy()
            self.enviado(resultado)

        def conferir():
            pagamentos = [linha.split() for linha in linhas.get("1.0", "end-1c").splitlines() if linha.strip()]
            if any(len(pagamento) != 2 for pagamento in pagamentos):
                falha("Falha no envio", self.t("Uma linha por pagamento: endereço e valor, separados por espaço."))
                return
            segredo = senha.get()
            ocupado(True)

            def cotacao(resultado):
                destinos, taxa = resultado
                rede = self.t("Rede de teste compartilhada" if self.compartilhado else "Rede de teste isolada")
                total = sum(Decimal(valor) for valor in destinos.values())
                detalhes = self.t(
                    "{0}\n\nDestinatários  {1}\nTotal  {2} REAL-26\nTaxa automática  {3} REAL-26",
                    rede, len(destinos), self.moedas(total), self.moedas(taxa),
                )
                if not self.aviso(self.t("Confirmar envio de teste"), detalhes,
                                  pai=formulario, confirmar=self.t("Enviar")):
                    ocupado(False)
                    return
                senha.config(state="normal")
                senha.delete(0, tk.END)
                senha.config(state="disabled")
                self.operacao(lambda: self.no.enviar_lote(destinos.items(), taxa, segredo), enviado, falha_envio)

            def falha_envio(erro, mensagem):
                if isinstance(erro, SenhaIncorreta):
                    falha("Senha incorreta", mensagem)
                    senha.focus_set()
                else:
                    formulario.destroy()
                    self.aviso(self.t("Falha no envio"), mensagem, cor=ERRO)

            self.operacao(lambda: self.no.estimar_taxa_lote(pagamentos), cotacao,
                          lambda _, mensagem: falha("Falha ao calcular a taxa", mensagem))

        botao = self.botao(formulario, self.t("Conferir envio"), conferir, True)
        botao.pack(anchor="w", padx=22, pady=19)
        linhas.focus_set()

    def enviado(self, resultado):
        txid, aviso = resultado
        mensagem = self.t("Identificador da transação:\n{0}", txid)
        if aviso:
            mensagem += "\n\n" + self.t(aviso)
        self.aviso(self.t("Pagamento submetido"), mensagem, cor=DOURADO if aviso else VERDE)
        self.operacao(self.ler_estado, self.atualizar)
