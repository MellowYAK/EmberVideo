# Spark: control Ember from a terminal

`spark.py` does everything Ember's MCP server does, and everything a person can do in the interface, with commands on this computer. It needs no MCP connection, relay, public address, account or model. A person can use it, and so can any AI assistant that can run a command.

```
spark status
spark tools voice
spark list_voices language=he
spark create_audio text="Hello" voice_id=general language=en
spark wait JOB_ID
spark save JOB_ID D:/out/hello.wav
```

Run `spark.cmd` in the Ember folder on Windows, or `.venv/bin/python spark.py` elsewhere. `spark help` prints every command.

## For an AI assistant

Start with `spark help`, then `spark tools` and `spark routes`. `spark help NAME` shows the fields of one tool, and `spark help POST PATH` those of one interface action. A plan file (`spark run PLAN.txt`) does many steps in one call. Exit code 3 means that the person has to be asked first.

## Teaching an AI chat to use it

Right-click Ember's icon beside the Windows clock and choose **Copy instructions for an AI chat**, then paste the text into any chat. `spark prompt` prints the same text. It is made from this installation, so it names the real folder and every tool this version has. An assistant with access to the computer runs the commands itself. A chat without access gives you each command to run and asks for its output.

`spark guide` prints the working instructions that Ember's MCP server gives to an assistant.

## Where the actions come from

Nothing is listed by hand. MCP tools are read from `ember_video/gateway.py`, and interface actions from the running studio and the control center. A new tool or action appears in Spark without a change here. The MCP server does not have to run: Spark uses the same code directly and starts only the studio service. Links to files and to the activity page in tool results are served by the gateway; `spark save` needs no link, and `spark start video_gateway` makes the links work.

## What works without internet

Everything that Ember makes on the computer: narration, dubbing of a local file, pictures, scenes, captions, music, rendering, voices and their training, provided that the models are installed. Files that a chat would send as a link are given as local paths.

These are online by nature: connecting, publishing to and managing YouTube or TikTok, comments, stock clips, downloads and updates. `spark tools` and `spark routes` mark them `internet`. With `--local`, or `EMBER_SPARK_LOCAL=1`, Spark refuses them. The list of online interface actions is `ONLINE` in `spark.py`; add to it when a new action leaves the computer.

## What is protected

- Deleting, archiving, publishing, replying, sharing, connecting an account and downloading need `--yes` on that one command. Without it nothing is sent.
- Before a change, Spark keeps the former settings, voice details or project in `%LOCALAPPDATA%/EmberVideo/Spark/before`. `spark before` lists these records. Putting one back is a normal save of its values.
- A file that exists is never overwritten.
- Services are not started while Ember is being installed or updated.

These rules help a careful user. They are not a security boundary: whoever can run Spark has the rights of the person at the computer.
