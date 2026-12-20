# Sabacc
## Video: https://youtu.be/pSN39eC3kik
## Play On the Website: http://sabacc.samuelanes.com
## Join the Sabacc Discord: https://discord.gg/AaYrNZjBus
## Description:
Sabacc, the space card game. A fast-paced, high-risk, perfect mixture of skill and luck. Engage in this perfect blend of deception, quick calculation, and strategy, with over 300 other users at http://sabacc.samuelanes.com

This web application currently contains three Sabacc variants **Traditional Sabacc**, **Corellian Spike Sabacc**, & **Kessel Sabacc**!. You can learn more about how to play by visiting http://sabacc.samuelanes.com/how-to-play.

## Tech Specs
- Backend (Flask)
    - Python
        - Werkzeug
    - SQLite
- Frontend (SvelteKit)
    - HTML
    - CSS
        - Bootsrap
    - TypeScript

## Join the Team!
If you are interested in helping with development, please join the Discord (https://discord.gg/AaYrNZjBus) and let us know. We really want to grow this project!

## Looking Forward - Future Improvements

### AI Sabacc Opponent
A large feature we might implement is an AI opponent.

### Gameplay Features
The door is wide open for new gameplay features. Ideas include:
- Tournaments
- Competitive Play
- Leaderboards
- Persistent Credits between games
- Different planets to play on
- Better playing UX and GUI (Click add credits, manual dice rolling, etc.)
- Other Sabacc Variants (Coruscant Shift)
- Prized Items for the Sabacc Pot

## Running the Project Locally
Start by cloning the repo (or download the code in a .zip):
`git clone https://github.com/Sabacc-Organization/Sabacc-Org.git`

Setup the server side by installing the Python dependencies. The app uses SQLite, so PostgreSQL is not required.
1. `cd server`
2. Install Python(==3.12.4) (https://www.python.org/downloads/) (or via terminal)
    - Install Pip if it did not install with Python
3. Install pip dependencies `pip install -r pipRequirements.txt`
4. Confirm the `DATABASE` value in `config.yml`. The default is the local SQLite file `sabacc.db`.
5. Run the backend with `flask run`

Tests and the isolated demo suite are documented in [DEMO.md](DEMO.md).

Setup the client side by installing Node.js, npm, and vite.
1. `cd client`
2. Install Node.js and npm (https://docs.npmjs.com/downloading-and-installing-node-js-and-npm) (or via terminal)
3. Making sure npm dependencies are installed: `npm install`
4. You can might need to install vite separately like this: `npm install --save-dev vite`
5. Run the frontend by using `npm run dev`

Now that you have everything installed and ready to go, open up a new terminal window in the project and `cd server`. Run the following command to start the backend `flask run`. Open up another new terminal window, `cd client`, and run the following command to start the frontend `npm run dev`. If everything is installed correctly you should be able to visit either http://127.0.0.1:5000 (backend) or http://localhost:5173 (frontend).

To run the automated tests or the demo suite, see [DEMO.md](DEMO.md).
