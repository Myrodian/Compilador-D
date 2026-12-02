from ttoken import TOKEN

class ErroSemantico(Exception):
    # lancada por Semantico.erro e capturada no Sintatico.traduz
    pass

class Bolha:
    # o que cada expressao devolve para quem a chamou: so o que o semantico precisa
    # para conferir tipos (o valor em si nao interessa, ja que nao geramos codigo)
    def __init__(self, valorEsq, tipoValor, ehLista):
        self.valorEsq = valorEsq     # bool: pode ficar a esquerda de uma atribuicao?
        self.tipoValor = tipoValor   # TOKEN.INT | TOKEN.FLOAT | TOKEN.STRING | TOKEN.BOOLEAN
                                     # TOKEN.VOID na chamada de funcao void; None na lista vazia []
        self.ehLista = ehLista       # bool: eh lista ou nao?

class Semantico:

    def __init__(self):
        self.tabelaSimbolos = []     # pilha de ambientes (dicionarios); o atual e o [0]
        self.tabelaFuncoes = {}      # funcoes nao tem escopo, entao e um dicionario so
        self.tabelaOperacoes = TOKEN.tabelaOperacoes()   # monta uma vez so

    def erro(self, tokenErro, msg):
        (token, lexema, linha, coluna) = tokenErro
        print(f"Erro semantico na linha {linha}, coluna {coluna}")
        print(msg)
        raise ErroSemantico()

    # ---------------------------------------- AMBIENTES ----------------------------------------

    def abreAmbiente(self):
        # empilha um ambiente novo, que passa a ser o atual
        self.tabelaSimbolos = [{}] + self.tabelaSimbolos

    def fechaAmbiente(self):
        # desempilha o ambiente atual junto com tudo que foi declarado nele
        self.tabelaSimbolos = self.tabelaSimbolos[1:]

    # ---------------------------------------- IDENTIFICADORES ----------------------------------------

    def declaraIdent(self, tokenIdent, tipo, lista):
        # tipo: TOKEN.INT | TOKEN.FLOAT | TOKEN.STRING para variavel, 'function' para funcao
        # lista: para variavel, bool dizendo se eh lista (int x | int x[]);
        #        para funcao, [retorno] + [parametros], cada parametro como (tipo, ehLista, ehRef)
        # a variavel so e procurada no ambiente atual, entao pode esconder uma de fora
        (token, lexema, linha, coluna) = tokenIdent
        if tipo == 'function':
            ambiente = self.tabelaFuncoes
        else:
            ambiente = self.tabelaSimbolos[0]
        if lexema in ambiente:
            self.erro(tokenIdent, f'Identificador "{lexema}" redeclarado')
        else:
            ambiente[lexema] = (tipo, lista)

    def consultaTipo(self, tokenIdent):
        # procura do ambiente atual para o mais externo; devolve (tipo, lista)
        (token, lexema, linha, coluna) = tokenIdent
        for ambiente in self.tabelaSimbolos:
            if lexema in ambiente:
                return ambiente[lexema]
        self.erro(tokenIdent, f'Identificador "{lexema}" nao declarado')

    def consultaFuncao(self, tokenIdent):
        # devolve (tipoRetorno, [parametros]) da funcao
        (token, lexema, linha, coluna) = tokenIdent
        if lexema in self.tabelaFuncoes:
            (tipo, lista) = self.tabelaFuncoes[lexema]
            return (lista[0], lista[1:])
        else:
            self.erro(tokenIdent, f'Funcao "{lexema}" nao declarada')

    # ---------------------------------------- TIPOS ----------------------------------------

    def nomeTipo(self, tipo, ehLista):
        # nome do tipo para as mensagens de erro: int, float[], lista vazia...
        if tipo is None:
            return 'lista vazia'
        elif ehLista:
            return TOKEN.msg(tipo) + '[]'
        else:
            return TOKEN.msg(tipo)

    def verificaTipo(self, tokenErro, onde, tipo, ehLista, bolha):
        # confere se o valor da bolha pode ser usado onde se espera (tipo, ehLista):
        # aceita o mesmo tipo, int onde se espera float e a lista vazia [] onde se espera lista
        tipoBolha = (bolha.tipoValor, bolha.ehLista)
        mesmoTipo = tipoBolha == (tipo, ehLista)
        intEmFloat = (tipo, ehLista) == (TOKEN.FLOAT, False) and tipoBolha == (TOKEN.INT, False)
        listaVazia = ehLista and tipoBolha == (None, True)
        if not (mesmoTipo or intEmFloat or listaVazia):
            esperado = self.nomeTipo(tipo, ehLista)
            veio = self.nomeTipo(bolha.tipoValor, bolha.ehLista)
            self.erro(tokenErro, f'{onde}: era esperado {esperado} mas veio {veio}')

    def tipoOperacao(self, tokenOp, esquerda, direita):
        # consulta a tabelaOperacoes e devolve a bolha do resultado;
        # esquerda e None nas operacoes unarias (+x, -x, not x)
        operador = tokenOp[0]
        if esquerda is None:
            chave = frozenset({operador, (direita.tipoValor, direita.ehLista)})
            descricao = f'{TOKEN.msg(operador)} {self.nomeTipo(direita.tipoValor, direita.ehLista)}'
        else:
            chave = frozenset({(esquerda.tipoValor, esquerda.ehLista), operador, (direita.tipoValor, direita.ehLista)})
            descricao = (f'{self.nomeTipo(esquerda.tipoValor, esquerda.ehLista)} {TOKEN.msg(operador)} '
                         f'{self.nomeTipo(direita.tipoValor, direita.ehLista)}')
        if chave in self.tabelaOperacoes:
            (tipo, ehLista) = self.tabelaOperacoes[chave]
            return Bolha(False, tipo, ehLista)   # resultado de operacao nao e variavel
        else:
            self.erro(tokenOp, f'Operacao invalida: {descricao}')

    def tipoLista(self, tokenErro, elementos):
        # tipo de um literal de lista [ ... ]: a chave na tabela e o conjunto dos tipos dos elementos
        chave = frozenset((elemento.tipoValor, elemento.ehLista) for elemento in elementos)
        if chave in self.tabelaOperacoes:
            (tipo, ehLista) = self.tabelaOperacoes[chave]
            return Bolha(False, tipo, ehLista)
        else:
            tipos = ', '.join(self.nomeTipo(elemento.tipoValor, elemento.ehLista) for elemento in elementos)
            self.erro(tokenErro, f'Lista com elementos de tipos incompativeis: {tipos}')

    def verificaIndice(self, tokenIdent, variavel, indice):
        # v[i]: v tem que ser lista e i tem que ser int; o resultado e um elemento,
        # que continua podendo receber atribuicao
        (token, lexema, linha, coluna) = tokenIdent
        if not variavel.ehLista:
            self.erro(tokenIdent, f'"{lexema}" nao e uma lista e nao pode ser indexado')
        else:
            self.verificaTipo(tokenIdent, f'Indice de "{lexema}"', TOKEN.INT, False, indice)
        return Bolha(True, variavel.tipoValor, False)

    def verificaIncremento(self, tokenOp, bolha):
        # ++x e --x: x tem que ser uma variavel int ou float
        operador = TOKEN.msg(tokenOp[0])
        if not bolha.valorEsq:
            self.erro(tokenOp, f'{operador} precisa de uma variavel')
        elif (bolha.tipoValor, bolha.ehLista) not in [(TOKEN.INT, False), (TOKEN.FLOAT, False)]:
            self.erro(tokenOp, f'{operador} so vale para int ou float, mas veio '
                               f'{self.nomeTipo(bolha.tipoValor, bolha.ehLista)}')
        return Bolha(False, bolha.tipoValor, False)

    # ---------------------------------------- FUNCOES ----------------------------------------

    def verificaChamada(self, tokenIdent, argumentos):
        # confere quantidade e tipo dos argumentos; devolve a bolha do retorno
        (token, lexema, linha, coluna) = tokenIdent
        (tipoRetorno, parametros) = self.consultaFuncao(tokenIdent)
        if len(argumentos) != len(parametros):
            self.erro(tokenIdent, f'Funcao "{lexema}" espera {len(parametros)} argumento(s) '
                                  f'mas recebeu {len(argumentos)}')
        for i in range(len(parametros)):
            (tipo, ehLista, ehRef) = parametros[i]
            argumento = argumentos[i]
            onde = f'Argumento {i + 1} de "{lexema}"'
            if ehRef and not argumento.valorEsq:
                self.erro(tokenIdent, f'{onde} e por referencia (&) e precisa ser uma variavel')
            elif ehRef and (argumento.tipoValor, argumento.ehLista) != (tipo, ehLista):
                # por referencia nao tem conversao: a funcao escreve direto na variavel
                esperado = self.nomeTipo(tipo, ehLista)
                veio = self.nomeTipo(argumento.tipoValor, argumento.ehLista)
                self.erro(tokenIdent, f'{onde} (por referencia): era esperado {esperado} mas veio {veio}')
            else:
                self.verificaTipo(tokenIdent, onde, tipo, ehLista, argumento)
        return Bolha(False, tipoRetorno, False)

    def verificaRetorno(self, tokenReturn, tipoFuncao, bolha):
        # bolha e None no "return;" sem expressao
        if tipoFuncao == TOKEN.VOID:
            if bolha is not None:
                self.erro(tokenReturn, 'Funcao void nao pode retornar valor')
        elif bolha is None:
            self.erro(tokenReturn, f'Funcao do tipo {TOKEN.msg(tipoFuncao)} precisa retornar um valor')
        else:
            self.verificaTipo(tokenReturn, 'Retorno', tipoFuncao, False, bolha)

    # ---------------------------------------- COMANDOS ----------------------------------------

    def verificaLaco(self, tokenComando, nivelLaco):
        # break e continue so valem dentro de loop, while ou for
        (token, lexema, linha, coluna) = tokenComando
        if nivelLaco == 0:
            self.erro(tokenComando, f'"{lexema}" fora de um laco')

    def verificaForIn(self, tokenVar, tokenLista):
        # for (a in v): v tem que ser lista e cada elemento tem que caber em a
        (tipoVar, varEhLista) = self.consultaTipo(tokenVar)
        (tipoLista, ehLista) = self.consultaTipo(tokenLista)
        if not ehLista:
            self.erro(tokenLista, f'"{tokenLista[1]}" nao e uma lista e nao pode ser percorrido')
        else:
            elemento = Bolha(False, tipoLista, False)
            self.verificaTipo(tokenVar, f'Variavel "{tokenVar[1]}" do for', tipoVar, varEhLista, elemento)

    def verificaLeitura(self, tokenIdent):
        # read(x): x tem que estar declarado e nao pode ser uma lista inteira
        (tipo, ehLista) = self.consultaTipo(tokenIdent)
        if ehLista:
            self.erro(tokenIdent, f'read nao le uma lista inteira: "{tokenIdent[1]}" e '
                                  f'{self.nomeTipo(tipo, ehLista)}')

    def verificaEscrita(self, tokenWrite, valores):
        # write(...): nenhum valor pode ser o retorno de uma funcao void
        for valor in valores:
            if valor.tipoValor == TOKEN.VOID:
                self.erro(tokenWrite, 'write nao pode escrever o retorno de uma funcao void')
