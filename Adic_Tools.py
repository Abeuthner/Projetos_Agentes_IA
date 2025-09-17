from openai import OpenAI
import os
import dotenv
from pathlib import Path
import requests
import json

# --- Carregar variáveis de ambiente ---
dotenv.load_dotenv(Path(__file__).parent / ".env")

OPENAI_API_KEY = os.getenv("OPENIA_API_KEY")
OPENWEATHER_KEY = os.getenv("CHAVE_API_OPENWEATHER")

client = OpenAI(api_key=OPENAI_API_KEY)


# --- Funções auxiliares ---
def fazer_request(url, parametros=None):
    """Faz uma requisição GET e retorna o JSON (ou None em caso de erro)."""
    try:
        resposta = requests.get(url=url, params=parametros, timeout=10)
        resposta.raise_for_status()
        return resposta.json()
    except requests.exceptions.RequestException as e:
        print(f"Erro na requisição HTTP: {e}")
        return None


def pegar_tempo_para_local(local):
    """Busca os dados de clima no OpenWeather para uma cidade."""
    url = "http://api.openweathermap.org/data/2.5/weather"
    params = {
        "appid": OPENWEATHER_KEY,
        "q": local,
        "units": "metric",
        "lang": "pt_br",
    }
    return fazer_request(url, params)


def obter_temperatura_atual(local, unidade="celsius"):
    """Obtém a temperatura atual para a cidade informada."""
    cidade = pegar_tempo_para_local(local)

    if not cidade or cidade.get("cod") != 200:
        return json.dumps(
            {"erro": f"Dados não encontrados para a cidade {local.upper()}"},
            ensure_ascii=False,
        )

    dados_temp = {
        "local": cidade["name"],
        "temperatura": cidade["main"]["temp"],
        "unidade": unidade,
    }
    return json.dumps(dados_temp, ensure_ascii=False)


# --- Função principal ---
def conversa_gpt():
    """Interface de conversa com GPT para consultar temperaturas."""
    print("Qual cidade deseja ver a temperatura? (ou 'sair' para encerrar):")

    mensagens = []

    tools = [
        {
            "type": "function",
            "function": {
                "name": "obter_temperatura_atual",
                "description": "Obtém a temperatura atual em uma dada cidade",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "local": {
                            "type": "string",
                            "description": "O nome da cidade. Ex: São Paulo",
                        },
                        "unidade": {
                            "type": "string",
                            "enum": ["celsius", "fahrenheit"],
                        },
                    },
                    "required": ["local"],
                },
            },
        }
    ]

    funcoes_disponiveis = {
        "obter_temperatura_atual": obter_temperatura_atual,
    }

    while True:
        pergunta = input("\nVocê: ")
        if pergunta.lower() in ["sair", "exit", "quit"]:
            print("Encerrando a conversa. Até mais!")
            break

        mensagens.append({"role": "user", "content": pergunta})

        resposta = client.chat.completions.create(
            model="gpt-4.1-nano-2025-04-14",
            messages=mensagens,
            tools=tools,
            tool_choice="auto",
        )

        mensagem_resp = resposta.choices[0].message
        tool_calls = mensagem_resp.tool_calls

        if tool_calls:
            mensagens.append(mensagem_resp)

            for tool_call in tool_calls:
                function_name = tool_call.function.name
                function_to_call = funcoes_disponiveis[function_name]
                function_args = json.loads(tool_call.function.arguments)

                # Executar a função
                function_response = function_to_call(
                    local=function_args.get("local"),
                    unidade=function_args.get("unidade"),
                )

                mensagens.append(
                    {
                        "tool_call_id": tool_call.id,
                        "role": "tool",
                        "name": function_name,
                        "content": function_response,
                    }
                )

            segunda_resposta = client.chat.completions.create(
                model="gpt-4.1-nano-2025-04-14",
                messages=mensagens,
            )

            mensagem_final = segunda_resposta.choices[0].message
            print(f"\n🤖 GPT: {mensagem_final.content}")
        else:
            print(f"\n🤖 GPT: {mensagem_resp.content}")


if __name__ == "__main__":
    conversa_gpt()