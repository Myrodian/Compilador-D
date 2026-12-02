from lexico import TOKEN, Lexico
from semantico import Semantico, Bolha, ErroSemantico

class Sintatico:

    def __init__(self, lexico):
        self.lexico = lexico
        self.tokenLido = None
        self.tokenEspiado = None
        self.semantico = Semantico()
        self.tipoFuncaoAtual = None   # tipo de retorno da funcao sendo analisada (para o return)
        self.nivelLaco = 0            # quantos lacos envolvem o comando atual (para break e continue)

    def traduz(self):
        self.tokenLido = self.lexico.getToken()
        try:
            self.prog()
            self.consome(TOKEN.EOF)
        except (SyntaxError, ErroSemantico):
            # a mensagem ja foi impressa por Sintatico.erro ou Semantico.erro;
            # qualquer outra excecao e bug do compilador e deve estourar
            return False
        print("Analise sintatica e semantica concluida sem erros")
        return True

    def tokenAtual(self):
        return self.tokenLido[0]

    def espia(self):
        # devolve o token seguinte ao tokenLido sem consumir nenhum dos dois;
        # so o FOR precisa disso (ver comRepeticao)
        if self.tokenEspiado is None:
            self.tokenEspiado = self.lexico.getToken()
        return self.tokenEspiado[0]

    def consome(self, tokenEsperado):
        if self.tokenAtual() == tokenEsperado:
            if self.tokenEspiado is not None:
                self.tokenLido = self.tokenEspiado
                self.tokenEspiado = None
            else:
                self.tokenLido = self.lexico.getToken()
        else:
            self.erro(TOKEN.msg(tokenEsperado))

    def consomeIdent(self):
        # consome() avanca o token, entao guarda a quadrupla antes:
        # o semantico precisa do lexema e da linha/coluna do ident
        token = self.tokenLido
        self.consome(TOKEN.IDENT)
        return token  # (token, lexema, linha, coluna)

    def erro(self, esperado):
        (token, lexema, linha, coluna) = self.tokenLido
        print(f"Erro na linha {linha}, coluna {coluna}")
        if token == TOKEN.ERRO:
            print(f'Erro lexico: "{lexema}" nao e um token valido')
        else:
            print(f'Era esperado {esperado} mas veio {TOKEN.msg(token)} "{lexema}"')
        raise SyntaxError()

    def testaLexico(self):
        self.tokenLido = self.lexico.getToken()
        (token, lexema, linha, coluna) = self.tokenLido
        while token != TOKEN.EOF:
            self.lexico.imprimeToken(self.tokenLido)
            self.tokenLido = self.lexico.getToken()
            (token, lexema, linha, coluna) = self.tokenLido

    # ----------------------- a partir daqui vamos seguir a gramática -------------

    # ---------------------------------------- FUNCOES ----------------------------------------

    def prog(self):
        # Prog -> Func RestoProg
        self.func()
        self.restoProg()

    def restoProg(self):
        # RestoProg -> LAMBDA | Func RestoProg
        # LAMBDA quando o arquivo acaba
        if self.tokenAtual() != TOKEN.EOF:
            self.func()
            self.restoProg()
        else:
            pass

    def func(self):
        # Func -> TipoFunc IDENT ( ListaArgs ) Corpo
        # os argumentos e o corpo dividem o mesmo ambiente, entao declarar no corpo
        # uma variavel com o nome de um argumento e redeclaracao; a funcao e
        # declarada antes do corpo para poder chamar a si mesma (recursao)
        tipoRetorno = self.tipoFunc()
        tokenIdent = self.consomeIdent()
        self.consome(TOKEN.ABRE_PARENTESES)
        args = self.listaArgs()
        self.consome(TOKEN.FECHA_PARENTESES)

        self.semantico.abreAmbiente()
        parametros = []
        for (tipo, ehRef, tokenArg, ehLista) in args:
            self.semantico.declaraIdent(tokenArg, tipo, ehLista)
            parametros.append((tipo, ehLista, ehRef))
        self.semantico.declaraIdent(tokenIdent, 'function', [tipoRetorno] + parametros)

        self.tipoFuncaoAtual = tipoRetorno
        self.corpo()
        self.semantico.fechaAmbiente()

    def tipoPrim(self):
        # TipoPrim -> INT | FLOAT | STRING
        # devolve o tipo lido
        if self.tokenAtual() == TOKEN.INT:
            self.consome(TOKEN.INT)
            return TOKEN.INT
        elif self.tokenAtual() == TOKEN.FLOAT:
            self.consome(TOKEN.FLOAT)
            return TOKEN.FLOAT
        elif self.tokenAtual() == TOKEN.STRING:
            self.consome(TOKEN.STRING)
            return TOKEN.STRING
        else:
            self.erro("um tipo (int, float ou string)")

    def tipoFunc(self):
        # TipoFunc -> VOID | TipoPrim
        # devolve o tipo de retorno lido
        if self.tokenAtual() == TOKEN.VOID:
            self.consome(TOKEN.VOID)
            return TOKEN.VOID
        else:
            return self.tipoPrim()

    def listaArgs(self):
        # ListaArgs -> LAMBDA | Arg RestoListaArgs
        # LAMBDA quando chega o ) que fecha os argumentos
        # devolve a lista dos argumentos, cada um como o arg() devolve
        if self.tokenAtual() != TOKEN.FECHA_PARENTESES:
            arg = self.arg()
            return [arg] + self.restoListaArgs()
        else:
            return []

    def restoListaArgs(self):
        # RestoListaArgs -> , Arg RestoListaArgs | LAMBDA
        if self.tokenAtual() == TOKEN.VIRGULA:
            self.consome(TOKEN.VIRGULA)
            arg = self.arg()
            return [arg] + self.restoListaArgs()
        else:
            return []

    def arg(self):
        # Arg -> TipoPrim OpcRef IDENT OpcColchete
        # devolve (tipo, ehRef, tokenIdent, ehLista) para a func declarar o argumento
        tipo = self.tipoPrim()
        ehRef = self.opcRef()
        tokenIdent = self.consomeIdent()
        ehLista = self.opcColchete()
        return (tipo, ehRef, tokenIdent, ehLista)

    def opcColchete(self):
        # OpcColchete -> LAMBDA | [ ]
        # devolve se eh lista
        if self.tokenAtual() == TOKEN.ABRE_COLCHETES:
            self.consome(TOKEN.ABRE_COLCHETES)
            self.consome(TOKEN.FECHA_COLCHETES)
            return True
        else:
            return False

    def opcRef(self):
        # OpcRef -> LAMBDA | &
        # devolve se eh passagem por referencia
        if self.tokenAtual() == TOKEN.REFERENCIA:
            self.consome(TOKEN.REFERENCIA)
            return True
        else:
            return False

    def corpo(self):
        # Corpo -> { ListaDeclar ListaCom }
        self.consome(TOKEN.ABRE_CHAVES)
        self.listaDeclar()
        self.listaCom()
        self.consome(TOKEN.FECHA_CHAVES)

    # ---------------------------------------- DECLARACOES ----------------------------------------

    def listaDeclar(self):
        # ListaDeclar -> LAMBDA | Declar ListaDeclar
        # declaracao sempre comeca com o tipo
        if self.tokenAtual() in [TOKEN.INT, TOKEN.FLOAT, TOKEN.STRING]:
            self.declar()
            self.listaDeclar()
        else:
            pass

    def declar(self):
        # Declar -> TipoPrim IDENT OpcColchete OpcInicializa ListaIdent ;
        # a variavel so e declarada depois da inicializacao: em "int x = x;" o x da direita nao existe
        tipo = self.tipoPrim()
        tokenIdent = self.consomeIdent()
        ehLista = self.opcColchete()
        valor = self.opcInicializa()
        if valor is not None:
            self.semantico.verificaTipo(tokenIdent, f'Inicializacao de "{tokenIdent[1]}"', tipo, ehLista, valor)
        self.semantico.declaraIdent(tokenIdent, tipo, ehLista)
        self.listaIdent(tipo)
        self.consome(TOKEN.PONTO_VIRGULA)

    def listaIdent(self, tipo):
        # ListaIdent -> LAMBDA | , IDENT OpcColchete ListaIdent
        # recebe o tipo da declaracao: em "int a, b[]" todos sao int
        if self.tokenAtual() == TOKEN.VIRGULA:
            self.consome(TOKEN.VIRGULA)
            tokenIdent = self.consomeIdent()
            ehLista = self.opcColchete()
            self.semantico.declaraIdent(tokenIdent, tipo, ehLista)
            self.listaIdent(tipo)
        else:
            pass

    def opcInicializa(self):
        # OpcInicializa -> LAMBDA | = Exp
        # devolve a bolha da expressao, ou None quando nao tem inicializacao
        if self.tokenAtual() == TOKEN.ATRIBUICAO:
            self.consome(TOKEN.ATRIBUICAO)
            return self.exp()
        else:
            return None

    # ---------------------------------------- COMANDOS ----------------------------------------

    def listaCom(self):
        # ListaCom -> LAMBDA | Com ListaCom
        # LAMBDA quando chega o } que fecha o bloco; o EOF entra para um
        # } esquecido virar "esperado }" em vez de erro no meio de um comando
        if self.tokenAtual() not in [TOKEN.FECHA_CHAVES, TOKEN.EOF]:
            self.com()
            self.listaCom()
        else:
            pass

    def com(self):
        # Com -> ComRepete | ComDecisao | ComIO | Exp ;
        # Com -> break ; | continue ; | return OpcExp ;
        # Com -> Bloco
        if self.tokenAtual() in [TOKEN.LOOP, TOKEN.WHILE, TOKEN.FOR]:
            self.comRepete()
        elif self.tokenAtual() == TOKEN.IF:
            self.comDecisao()
        elif self.tokenAtual() in [TOKEN.READ, TOKEN.WRITE]:
            self.comIO()
        elif self.tokenAtual() == TOKEN.BREAK:
            tokenBreak = self.tokenLido
            self.consome(TOKEN.BREAK)
            self.semantico.verificaLaco(tokenBreak, self.nivelLaco)
            self.consome(TOKEN.PONTO_VIRGULA)
        elif self.tokenAtual() == TOKEN.CONTINUE:
            tokenContinue = self.tokenLido
            self.consome(TOKEN.CONTINUE)
            self.semantico.verificaLaco(tokenContinue, self.nivelLaco)
            self.consome(TOKEN.PONTO_VIRGULA)
        elif self.tokenAtual() == TOKEN.RETURN:
            tokenReturn = self.tokenLido
            self.consome(TOKEN.RETURN)
            valor = self.opcExp()
            self.semantico.verificaRetorno(tokenReturn, self.tipoFuncaoAtual, valor)
            self.consome(TOKEN.PONTO_VIRGULA)
        elif self.tokenAtual() == TOKEN.ABRE_CHAVES:
            self.bloco()
        else:
            self.exp()
            self.consome(TOKEN.PONTO_VIRGULA)

    def bloco(self):
        # Bloco -> Corpo
        # todo bloco abre um ambiente proprio: o que e declarado nele some no }
        self.semantico.abreAmbiente()
        self.corpo()
        self.semantico.fechaAmbiente()

    def comRepete(self):
        # ComRepete -> loop Bloco
        # ComRepete -> while ( Exp ) Bloco
        # ComRepete -> for ( RestoComRepete
        # o nivelLaco sobe durante o bloco do laco, que e onde break e continue valem
        if self.tokenAtual() == TOKEN.LOOP:
            self.consome(TOKEN.LOOP)
            self.nivelLaco += 1
            self.bloco()
            self.nivelLaco -= 1
        elif self.tokenAtual() == TOKEN.WHILE:
            tokenWhile = self.tokenLido
            self.consome(TOKEN.WHILE)
            self.consome(TOKEN.ABRE_PARENTESES)
            condicao = self.exp()
            self.semantico.verificaTipo(tokenWhile, 'Condicao do while', TOKEN.BOOLEAN, False, condicao)
            self.consome(TOKEN.FECHA_PARENTESES)
            self.nivelLaco += 1
            self.bloco()
            self.nivelLaco -= 1
        else:
            self.consome(TOKEN.FOR)
            self.consome(TOKEN.ABRE_PARENTESES)
            self.restoComRepete()

    def restoComRepete(self):
        # RestoComRepete -> ident in ident ) Bloco
        # RestoComRepete -> OpcExp ; OpcExp ; OpcExp ) Bloco
        # o OpcExp tambem pode comecar com ident ("a in v" e "a = 0"), entao
        # so o token depois do ident decide qual producao usar: por isso o espia()
        if self.tokenAtual() == TOKEN.IDENT and self.espia() == TOKEN.IN:
            tokenVar = self.consomeIdent()
            self.consome(TOKEN.IN)
            tokenLista = self.consomeIdent()
            self.semantico.verificaForIn(tokenVar, tokenLista)
        else:
            self.opcExp()
            self.consome(TOKEN.PONTO_VIRGULA)
            tokenCondicao = self.tokenLido
            condicao = self.opcExp()
            if condicao is not None:
                self.semantico.verificaTipo(tokenCondicao, 'Condicao do for', TOKEN.BOOLEAN, False, condicao)
            self.consome(TOKEN.PONTO_VIRGULA)
            self.opcExp()
        self.consome(TOKEN.FECHA_PARENTESES)
        self.nivelLaco += 1
        self.bloco()
        self.nivelLaco -= 1

    def comDecisao(self):
        # ComDecisao -> IF ( Exp ) Bloco ListaElif ElseOpc
        tokenIf = self.tokenLido
        self.consome(TOKEN.IF)
        self.consome(TOKEN.ABRE_PARENTESES)
        condicao = self.exp()
        self.semantico.verificaTipo(tokenIf, 'Condicao do if', TOKEN.BOOLEAN, False, condicao)
        self.consome(TOKEN.FECHA_PARENTESES)
        self.bloco()
        self.listaElif()
        self.elseOpc()

    def listaElif(self):
        # ListaElif -> LAMBDA | ELIF ( Exp ) Bloco ListaElif
        if self.tokenAtual() == TOKEN.ELIF:
            tokenElif = self.tokenLido
            self.consome(TOKEN.ELIF)
            self.consome(TOKEN.ABRE_PARENTESES)
            condicao = self.exp()
            self.semantico.verificaTipo(tokenElif, 'Condicao do elif', TOKEN.BOOLEAN, False, condicao)
            self.consome(TOKEN.FECHA_PARENTESES)
            self.bloco()
            self.listaElif()
        else:
            pass

    def elseOpc(self):
        # ElseOpc -> LAMBDA | ELSE Bloco
        if self.tokenAtual() == TOKEN.ELSE:
            self.consome(TOKEN.ELSE)
            self.bloco()
        else:
            pass

    def comIO(self):
        # ComIO -> READ ( IDENT ) ; | WRITE ( ListaExp ) ;
        if self.tokenAtual() == TOKEN.READ:
            self.consome(TOKEN.READ)
            self.consome(TOKEN.ABRE_PARENTESES)
            tokenIdent = self.consomeIdent()
            self.semantico.verificaLeitura(tokenIdent)
            self.consome(TOKEN.FECHA_PARENTESES)
            self.consome(TOKEN.PONTO_VIRGULA)
        else:
            tokenWrite = self.tokenLido
            self.consome(TOKEN.WRITE)
            self.consome(TOKEN.ABRE_PARENTESES)
            valores = self.listaExp()
            self.semantico.verificaEscrita(tokenWrite, valores)
            self.consome(TOKEN.FECHA_PARENTESES)
            self.consome(TOKEN.PONTO_VIRGULA)

    def listaExp(self):
        # ListaExp -> Exp RestoListaExp
        # devolve a lista das bolhas de cada expressao
        valor = self.exp()
        return [valor] + self.restoListaExp()

    def restoListaExp(self):
        # RestoListaExp -> , Exp RestoListaExp | LAMBDA
        if self.tokenAtual() == TOKEN.VIRGULA:
            self.consome(TOKEN.VIRGULA)
            valor = self.exp()
            return [valor] + self.restoListaExp()
        else:
            return []

    # ---------------------------------------- EXPRESSOES ----------------------------------------
    # cada metodo devolve a Bolha da expressao que reconheceu; os Resto* recebem a
    # bolha do operando da esquerda e devolvem a bolha do resultado

    def opcExp(self):
        # OpcExp -> LAMBDA | Zero
        # LAMBDA quando chega o que vem depois dela: ; (return e for) ou ) (for)
        # devolve None no LAMBDA
        if self.tokenAtual() not in [TOKEN.PONTO_VIRGULA, TOKEN.FECHA_PARENTESES]:
            return self.zero()
        else:
            return None

    def exp(self):
        # Exp -> Zero
        return self.zero()

    def zero(self):
        # Zero -> ++ Um | -- Um | Um
        if self.tokenAtual() in [TOKEN.INCREMENTO, TOKEN.DECREMENTO]:
            tokenOp = self.tokenLido
            self.consome(self.tokenAtual())
            valor = self.um()
            return self.semantico.verificaIncremento(tokenOp, valor)
        else:
            return self.um()

    def um(self):
        # Um -> Dois RestoUm
        esquerda = self.dois()
        return self.restoUm(esquerda)

    def restoUm(self, esquerda):
        # RestoUm -> OR Dois RestoUm | LAMBDA
        if self.tokenAtual() == TOKEN.OR:
            tokenOp = self.tokenLido
            self.consome(TOKEN.OR)
            direita = self.dois()
            resultado = self.semantico.tipoOperacao(tokenOp, esquerda, direita)
            return self.restoUm(resultado)
        else:
            return esquerda

    def dois(self):
        # Dois -> Tres RestoDois
        esquerda = self.tres()
        return self.restoDois(esquerda)

    def restoDois(self, esquerda):
        # RestoDois -> AND Tres RestoDois | LAMBDA
        if self.tokenAtual() == TOKEN.AND:
            tokenOp = self.tokenLido
            self.consome(TOKEN.AND)
            direita = self.tres()
            resultado = self.semantico.tipoOperacao(tokenOp, esquerda, direita)
            return self.restoDois(resultado)
        else:
            return esquerda

    def tres(self):
        # Tres -> NOT Tres | Quatro
        if self.tokenAtual() == TOKEN.NOT:
            tokenOp = self.tokenLido
            self.consome(TOKEN.NOT)
            valor = self.tres()
            return self.semantico.tipoOperacao(tokenOp, None, valor)
        else:
            return self.quatro()

    def quatro(self):
        # Quatro -> Cinco Resto4
        esquerda = self.cinco()
        return self.resto4(esquerda)

    def resto4(self, esquerda):
        # Resto4 -> > Cinco | >= Cinco | < Cinco | <= Cinco
        # Resto4 -> == Cinco | != Cinco | LAMBDA
        if self.tokenAtual() in TOKEN.oprel():
            tokenOp = self.tokenLido
            self.consome(self.tokenAtual())
            direita = self.cinco()
            return self.semantico.tipoOperacao(tokenOp, esquerda, direita)
        else:
            return esquerda

    def cinco(self):
        # Cinco -> Seis RestoCinco
        esquerda = self.seis()
        return self.restoCinco(esquerda)

    def restoCinco(self, esquerda):
        # RestoCinco -> + Seis RestoCinco | - Seis RestoCinco | LAMBDA
        if self.tokenAtual() in [TOKEN.SOMA, TOKEN.SUBTRACAO]:
            tokenOp = self.tokenLido
            self.consome(self.tokenAtual())
            direita = self.seis()
            resultado = self.semantico.tipoOperacao(tokenOp, esquerda, direita)
            return self.restoCinco(resultado)
        else:
            return esquerda

    def seis(self):
        # Seis -> Sete RestoSeis
        esquerda = self.sete()
        return self.restoSeis(esquerda)

    def restoSeis(self, esquerda):
        # RestoSeis -> LAMBDA | * Sete RestoSeis | / Sete RestoSeis
        # RestoSeis -> div Sete RestoSeis | mod Sete RestoSeis
        if self.tokenAtual() in [TOKEN.MULTIPLICACAO, TOKEN.DIVISAO, TOKEN.DIV, TOKEN.MOD]:
            tokenOp = self.tokenLido
            self.consome(self.tokenAtual())
            direita = self.sete()
            resultado = self.semantico.tipoOperacao(tokenOp, esquerda, direita)
            return self.restoSeis(resultado)
        else:
            return esquerda

    def sete(self):
        # Sete -> + Sete | - Sete | Oito
        if self.tokenAtual() in [TOKEN.SOMA, TOKEN.SUBTRACAO]:
            tokenOp = self.tokenLido
            self.consome(self.tokenAtual())
            valor = self.sete()
            return self.semantico.tipoOperacao(tokenOp, None, valor)
        else:
            return self.oito()

    def oito(self):
        # Oito -> ident OpcPos = Oito | Folha
        # Folha -> ident RestoFolha tambem comeca com ident, e nem espiando um
        # token da para decidir: "v[i] = 1" e "v[i] + 1" so se separam depois
        # do "]". Por isso o ident em comum foi fatorado:
        #   Oito       -> ident RestoIdent | Folha      (Folha sem o ident)
        #   RestoIdent -> ( ListaParam )                (RestoFolha da chamada)
        #               | OpcPos OpcAtrib               (RestoFolha LAMBDA / [ Zero ] e a atribuicao)
        #   OpcAtrib   -> = Oito | LAMBDA
        # OpcPos -> [ Exp ] e RestoFolha -> [ Zero ] sao iguais, ja que Exp -> Zero
        if self.tokenAtual() == TOKEN.IDENT:
            tokenIdent = self.consomeIdent()
            return self.restoIdent(tokenIdent)
        else:
            return self.folha()

    def restoIdent(self, tokenIdent):
        # RestoIdent -> ( ListaParam ) | OpcPos OpcAtrib
        # com ( e chamada de funcao; sem, e uso de variavel (que pode receber atribuicao)
        if self.tokenAtual() == TOKEN.ABRE_PARENTESES:
            self.consome(TOKEN.ABRE_PARENTESES)
            argumentos = self.listaParam()
            self.consome(TOKEN.FECHA_PARENTESES)
            return self.semantico.verificaChamada(tokenIdent, argumentos)
        else:
            (tipo, ehLista) = self.semantico.consultaTipo(tokenIdent)
            variavel = Bolha(True, tipo, ehLista)
            variavel = self.opcPos(tokenIdent, variavel)
            return self.opcAtrib(tokenIdent, variavel)

    def opcAtrib(self, tokenIdent, destino):
        # OpcAtrib -> = Oito | LAMBDA
        # recebe a bolha da variavel que esta a esquerda do =
        if self.tokenAtual() == TOKEN.ATRIBUICAO:
            self.consome(TOKEN.ATRIBUICAO)
            valor = self.oito()
            self.semantico.verificaTipo(tokenIdent, f'Atribuicao a "{tokenIdent[1]}"',
                                        destino.tipoValor, destino.ehLista, valor)
            return Bolha(False, destino.tipoValor, destino.ehLista)
        else:
            return destino

    def opcPos(self, tokenIdent, variavel):
        # OpcPos -> LAMBDA | [ Exp ]
        # com [ ], a bolha da lista inteira vira a bolha de um elemento
        if self.tokenAtual() == TOKEN.ABRE_COLCHETES:
            self.consome(TOKEN.ABRE_COLCHETES)
            indice = self.exp()
            self.consome(TOKEN.FECHA_COLCHETES)
            return self.semantico.verificaIndice(tokenIdent, variavel, indice)
        else:
            return variavel

    def folha(self):
        # Folha -> valorInt | valorFloat | valorString | ValorLista
        # Folha -> ( Zero )
        # (Folha -> ident RestoFolha esta em Oito)
        if self.tokenAtual() == TOKEN.VALORINT:
            self.consome(TOKEN.VALORINT)
            return Bolha(False, TOKEN.INT, False)
        elif self.tokenAtual() == TOKEN.VALORFLOAT:
            self.consome(TOKEN.VALORFLOAT)
            return Bolha(False, TOKEN.FLOAT, False)
        elif self.tokenAtual() == TOKEN.VALORSTRING:
            self.consome(TOKEN.VALORSTRING)
            return Bolha(False, TOKEN.STRING, False)
        elif self.tokenAtual() == TOKEN.ABRE_COLCHETES:
            return self.valorLista()
        elif self.tokenAtual() == TOKEN.ABRE_PARENTESES:
            self.consome(TOKEN.ABRE_PARENTESES)
            valor = self.zero()
            self.consome(TOKEN.FECHA_PARENTESES)
            return valor
        else:
            self.erro("uma expressao")

    def valorLista(self):
        # ValorLista -> [ ListaParam ]
        tokenAbre = self.tokenLido
        self.consome(TOKEN.ABRE_COLCHETES)
        elementos = self.listaParam()
        self.consome(TOKEN.FECHA_COLCHETES)
        return self.semantico.tipoLista(tokenAbre, elementos)

    def listaParam(self):
        # ListaParam -> LAMBDA | Param RestoListaParam
        # LAMBDA quando chega o ) da chamada ou o ] da lista
        # devolve a lista das bolhas de cada parametro
        if self.tokenAtual() not in [TOKEN.FECHA_PARENTESES, TOKEN.FECHA_COLCHETES]:
            valor = self.param()
            return [valor] + self.restoListaParam()
        else:
            return []

    def restoListaParam(self):
        # RestoListaParam -> , Param RestoListaParam | LAMBDA
        if self.tokenAtual() == TOKEN.VIRGULA:
            self.consome(TOKEN.VIRGULA)
            valor = self.param()
            return [valor] + self.restoListaParam()
        else:
            return []

    def param(self):
        # Param -> Zero
        return self.zero()


# inicia a traducao
if __name__ == "__main__":
    sintatico = Sintatico(Lexico("sampleTest.txt"))
    sintatico.traduz()
