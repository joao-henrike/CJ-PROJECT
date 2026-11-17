# Modelo de dados

[Índice da área](README.md) · [Documentação](../README.md)

Relações principais: customers → users e accounts; accounts → transactions (origem/destino), pix_keys, payment_cards e scheduled_transfers; customers → sessões e configurações de segurança. As FKs e constraints exatas são definidas no [schema SQL](../../db/mariadb/001_schema.sql). Consulte [dicionário](dicionario-de-dados.md).
