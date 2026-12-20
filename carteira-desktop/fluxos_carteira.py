# Distribuído sob a licença MIT. Consulte COPYING.
"""Fluxos da carteira para abertura, pagamentos e recuperação."""

from decimal import Decimal
import tkinter as tk
from tkinter import ttk

from dialogos import Entrada, SeletorCarteira
from no_real26 import EnderecosEsgotados, ErroLinhaLote, ErroNo, FraseNecessaria, MINIMO_SENHA_NOVA, SenhaIncorreta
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
        escolha = tk.Toplevel(self.janela)
        escolha.title(self.t("Enviar REAL-26"))
        escolha.configure(bg=PAINEL)
        escolha.transient(self.janela)
        escolha.resizable(False, False)
        escolha.grab_set()
        escolha.after_idle(lambda: self.colorir_titulo(escolha) if escolha.winfo_exists() else None)
        self.texto(escolha, self.t("Enviar REAL-26"), tamanho=20, peso="bold").pack(
            anchor="w", padx=22, pady=(20, 12)
        )
        acoes = tk.Frame(escolha, bg=PAINEL)
        acoes.pack(padx=22, pady=(0, 20))

        def abrir(acao):
            escolha.destroy()
            acao()

        principal = self.botao(acoes, self.t("Envio individual"), lambda: abrir(self.enviar_individual), True)
        principal.pack(side="left", padx=(0, 8))
        self.botao(acoes, self.t("Enviar em lote"), lambda: abrir(self.enviar_lote)).pack(side="left")
        escolha.bind("<Escape>", lambda _: escolha.destroy())
        principal.focus_set()

    def enviar_individual(self):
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
            for widget in (*campos, botao):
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
        quadro = tk.Frame(formulario, bg=PAINEL)
        quadro.pack(fill="both", expand=True, padx=22)
        rolagem = ttk.Scrollbar(quadro)
        rolagem.pack(side="right", fill="y")
        tabela = ttk.Treeview(quadro, columns=("endereco", "valor"), selectmode="browse", show="headings",
                              height=8, style="Real26.Treeview", yscrollcommand=rolagem.set)
        tabela.heading("endereco", text=self.t("Endereço do destinatário"), anchor="w")
        tabela.heading("valor", text=self.t("Valor (REAL-26)"), anchor="e")
        tabela.column("endereco", width=465, minwidth=300)
        tabela.column("valor", width=130, anchor="e", stretch=False)
        tabela.pack(side="left", fill="both", expand=True)
        rolagem.config(command=tabela.yview)

        editor = tk.Frame(formulario, bg=PAINEL)
        editor.pack(fill="x", padx=22, pady=(10, 0))
        campos = (tk.StringVar(master=formulario), tk.StringVar(master=formulario))
        entradas = []
        for coluna, (titulo, variavel) in enumerate(zip(("Endereço do destinatário", "Valor"), campos)):
            self.texto(editor, self.t(titulo), cor=SUAVE).grid(row=0, column=coluna, sticky="w", padx=(0, 8))
            entrada = ttk.Entry(editor, textvariable=variavel, width=16 if coluna else 48)
            entrada.grid(row=1, column=coluna, sticky="ew", padx=(0, 8), pady=(4, 0))
            entradas.append(entrada)
        editor.columnconfigure(0, weight=1)

        mensagem = self.texto(formulario, "", cor=ERRO, wraplength=600, justify="left")
        mensagem.pack(anchor="w", padx=22, pady=(8, 0))
        totalizador = self.texto(formulario, "", cor=DOURADO, tamanho=13, peso="bold")
        totalizador.pack(anchor="w", padx=22, pady=(5, 0))
        linha_editada = None
        bloqueado = False

        def pagamentos_atuais():
            # A Treeview pode converter os valores numéricos ao lê-los.
            return [tuple(map(str, tabela.item(item, "values"))) for item in tabela.get_children()]

        def atualizar_total():
            pagamentos = pagamentos_atuais()
            total = sum((Decimal(valor) for _, valor in pagamentos), Decimal(0))
            totalizador.config(text=self.t("{0} destinatários · Total {1} REAL-26", len(pagamentos), self.moedas(total)))
            botao.config(state="normal" if len(pagamentos) >= 2 and not bloqueado else "disabled")

        def ocupar(sim):
            nonlocal bloqueado
            bloqueado = sim
            for widget in (*entradas, salvar, remover, importar, limpar):
                widget.config(state="disabled" if sim else "normal")
            formulario.protocol("WM_DELETE_WINDOW", (lambda: None) if sim else formulario.destroy)
            atualizar_total()

        def limpar_editor():
            nonlocal linha_editada
            linha_editada = None
            for campo in campos:
                campo.set("")
            salvar.config(text=self.t("Adicionar pagamento"))
            entradas[0].focus_set()

        def salvar_linha():
            endereco, valor = (campo.get().strip() for campo in campos)
            try:
                if not endereco or any(c.isspace() for c in endereco):
                    raise ErroNo("Informe um endereço ML-DSA-65 válido da rede selecionada.")
                if any(i != linha_editada and tabela.item(i, "values")[0] == endereco for i in tabela.get_children()):
                    raise ErroNo("Endereço duplicado no lote.")
                valor = self.no.quantia(valor)
            except ErroNo as erro:
                mensagem.config(text=self.t(str(erro)))
                return
            if linha_editada is None:
                tabela.see(tabela.insert("", "end", values=(endereco, valor)))
            else:
                tabela.item(linha_editada, values=(endereco, valor))
            mensagem.config(text="")
            limpar_editor()
            atualizar_total()

        def editar_linha(evento):
            nonlocal linha_editada
            if bloqueado:
                return
            item = tabela.identify_row(evento.y) if evento.type == tk.EventType.ButtonPress else tabela.focus()
            if item and item != linha_editada:
                if any(campo.get().strip() for campo in campos):
                    mensagem.config(text=self.t("Salve ou limpe a linha em edição antes de continuar."))
                    return
                linha_editada = item
                for campo, valor in zip(campos, tabela.item(item, "values")):
                    campo.set(str(valor))
                salvar.config(text=self.t("Salvar alteração"))
                entradas[0].focus_set()
                mensagem.config(text="")

        def remover_linha():
            for item in tabela.selection():
                if item == linha_editada:
                    limpar_editor()
                tabela.delete(item)
            mensagem.config(text="")
            atualizar_total()

        def importar_linhas():
            try:
                texto = formulario.clipboard_get()
            except tk.TclError:
                mensagem.config(text=self.t("Nenhum pagamento foi encontrado na área de transferência."))
                return
            novos = []
            enderecos = {endereco for endereco, _ in pagamentos_atuais()}
            for numero, linha in enumerate(texto.splitlines(), 1):
                if not linha.strip():
                    continue
                try:
                    partes = linha.split()
                    if len(partes) != 2:
                        raise ErroNo("Uma linha por pagamento: endereço e valor, separados por espaço.")
                    endereco, valor = partes
                    if endereco in enderecos:
                        raise ErroNo("Endereço duplicado no lote.")
                    novos.append((endereco, self.no.quantia(valor)))
                    enderecos.add(endereco)
                except ErroNo as erro:
                    mensagem.config(text=self.t("Linha {0}: {1}", numero, self.t(str(erro))))
                    return
            if not novos:
                mensagem.config(text=self.t("Nenhum pagamento foi encontrado na área de transferência."))
                return
            for pagamento in novos:
                tabela.insert("", "end", values=pagamento)
            mensagem.config(text="")
            atualizar_total()

        def falha(titulo, erro):
            ocupar(False)
            self.aviso(self.t(titulo), erro, pai=formulario, cor=ERRO)

        def enviado(resultado):
            formulario.destroy()
            self.enviado(resultado)

        def conferir():
            if any(campo.get().strip() for campo in campos):
                mensagem.config(text=self.t("Salve ou limpe a linha em edição antes de continuar."))
                return
            pagamentos = pagamentos_atuais()
            ocupar(True)

            def cotacao(resultado):
                destinos, taxa = resultado
                rede = self.t("Rede de teste compartilhada" if self.compartilhado else "Rede de teste isolada")
                total = sum(Decimal(valor) for valor in destinos.values())
                detalhes = self.t(
                    "{0}\n\nDestinatários  {1}\nTotal  {2} REAL-26\nTaxa automática  {3} REAL-26",
                    rede, len(destinos), self.moedas(total), self.moedas(taxa),
                )
                pagamentos_revisados = [
                    f"{self.moedas(valor)} REAL-26\n{endereco}\n"
                    for endereco, valor in destinos.items()
                ]
                if not self.aviso(self.t("Confirmar envio de teste"), detalhes,
                                  pai=formulario, confirmar=self.t("Enviar"), detalhes=pagamentos_revisados):
                    ocupar(False)
                    return
                segredo = Entrada(formulario, self.t("Senha da carteira"),
                                  self.t("Informe a senha para autorizar este pagamento."),
                                  self.t, oculto=True).result
                formulario.grab_set()
                if segredo is None:
                    ocupar(False)
                    return
                self.operacao(lambda: self.no.enviar_lote(destinos.items(), taxa, segredo), enviado, falha_envio)

            def falha_envio(erro, texto):
                if isinstance(erro, SenhaIncorreta):
                    falha("Senha incorreta", texto)
                else:
                    formulario.destroy()
                    self.aviso(self.t("Falha no envio"), texto, cor=ERRO)

            def falha_cotacao(erro, texto):
                if isinstance(erro, ErroLinhaLote):
                    ocupar(False)
                    item = tabela.get_children()[erro.linha - 1]
                    tabela.selection_set(item)
                    tabela.focus(item)
                    tabela.see(item)
                    mensagem.config(text=self.t("Linha {0}: {1}", erro.linha, texto))
                else:
                    falha("Falha ao calcular a taxa", texto)

            self.operacao(lambda: self.no.estimar_taxa_lote(pagamentos), cotacao, falha_cotacao)

        acoes = tk.Frame(formulario, bg=PAINEL)
        acoes.pack(fill="x", padx=22, pady=(10, 18))
        salvar = self.botao(editor, self.t("Adicionar pagamento"), salvar_linha)
        salvar.grid(row=1, column=2, sticky="ew")
        limpar = self.botao(acoes, self.t("Limpar edição"), limpar_editor)
        limpar.pack(side="left", padx=(0, 6))
        remover = self.botao(acoes, self.t("Remover linha"), remover_linha)
        remover.pack(side="left", padx=(0, 6))
        importar = self.botao(acoes, self.t("Colar lista"), importar_linhas)
        importar.pack(side="left")
        botao = self.botao(acoes, self.t("Conferir envio"), conferir, True)
        botao.pack(side="right")
        tabela.bind("<Double-1>", editar_linha)
        tabela.bind("<Return>", editar_linha)
        atualizar_total()
        entradas[0].focus_set()

    def enviado(self, resultado):
        txid, aviso = resultado
        mensagem = self.t("Identificador da transação:\n{0}", txid)
        if aviso:
            mensagem += "\n\n" + self.t(aviso)
        self.aviso(self.t("Pagamento submetido"), mensagem, cor=DOURADO if aviso else VERDE)
        self.operacao(self.ler_estado, self.atualizar)
