
"""
Columbia's COMS W4111.001 Introduction to Databases
Example Webserver
To run locally:
    python server.py
Go to http://localhost:8111 in your browser.
A debugger such as "pdb" may be helpful for debugging.
Read about it online.
"""

import os
from sqlalchemy import *
from sqlalchemy.pool import NullPool
from flask import Flask, request, render_template, g, redirect, Response        # g is a namespace object storing global data/context

tmpl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
app = Flask(__name__, template_folder=tmpl_dir)


# database credentials and URI to connect to postgresql database
DATABASE_USERNAME = "ss7373"
DATABASE_PASSWRD = "392982"
DATABASE_HOST = "34.148.223.31"
DATABASEURI = f"postgresql://{DATABASE_USERNAME}:{DATABASE_PASSWRD}@{DATABASE_HOST}/proj1part2"

# creates database engine that knows how to connect to the URI above
engine = create_engine(DATABASEURI)

# example of running queries in your database
with engine.connect() as conn:
    create_table_command = """
    CREATE TABLE IF NOT EXISTS test (
        id serial,
        name text
    )
    """
    # res = conn.execute(text(create_table_command))
    # insert_table_command = """INSERT INTO test(name) VALUES ('grace hopper'), ('alan turing'), ('ada lovelace')"""
    # res = conn.execute(text(insert_table_command))
    # # you need to commit for create, insert, update queries to reflect
    # conn.commit()


@app.before_request
def before_request():
    """
    This function is run at the beginning of every web request 
    (every time you enter an address in the web browser).
    We use it to setup a database connection that can be used throughout the request.

    The variable g is globally accessible.
    """
    try:
        # setup g object before each request to refer to db connection object
        g.conn = engine.connect()
    except:
        print("uh oh, problem connecting to database")
        import traceback; traceback.print_exc()
        g.conn = None

@app.teardown_request
def teardown_request(exception):
    """
    At the end of the web request, this makes sure to close the database connection.
    If you don't, the database could run out of memory!
    """
    try:
        # close connection after each request
        g.conn.close()
    except Exception as e:
        pass


#
# Example of a detail page
#
@app.route('/detail')
def detail():
    store_name = "Brewed Awakening"

    select_query = f"SELECT * from coffeeshop WHERE store_name = '{store_name}';"

    cursor = g.conn.execute(text(select_query))
    store_info = cursor.fetchone()
    
    select_query = f"""SELECT c.first_name, r.rating, r.comment, r.review_date
                    FROM customer AS c
                    JOIN review AS r ON c.customer_id=r.customer_id
                    JOIN coffeeshop AS cs ON cs.store_id=r.store_id
                    WHERE cs.store_name='{store_name}';"""
    
    cursor = g.conn.execute(text(select_query))
    review_info = []
    for row in cursor:
        review_info.append(row)
    
    cursor.close()
    return render_template("detail.html", store_info=store_info, review_info=review_info)


#
# Home page
#
@app.route('/')
def index():
    """
    request is a special object that Flask provides to access web request information:

    request.method:   "GET" or "POST"
    request.form:     if the browser submitted a form, this contains the data in the form
    request.args:     dictionary of URL arguments, e.g., {a:1, b:2} for http://localhost?a=1&b=2

    See its API: https://flask.palletsprojects.com/en/1.1.x/api/#incoming-request-data
    """

    # DEBUG: this is debugging code to see what request looks like
    print(request.args)


    # select all store data from the coffeeshop table
    select_query = "SELECT store_name, address, open_time, close_time from coffeeshop"
    cursor = g.conn.execute(text(select_query))

    shops = cursor.fetchall()
    cursor.close()

    # use jinja templates to dynammicaly generate HTML
    context = {}
    context["shops"] = shops

    return render_template("index.html", **context)

#
# This is an example of a different path
#
@app.route('/another')
def another():
    return render_template("another.html")


# Example of adding new data to the database
@app.route('/add', methods=['POST'])
def add():
    # accessing form inputs from user
    name = request.form['name']
    
    # passing params in for each variable into query
    params = {}
    params["new_name"] = name
    g.conn.execute(text('INSERT INTO test(name) VALUES (:new_name)'), params)
    g.conn.commit()
    return redirect('/')


@app.route('/login')
def login():
    abort(401)
    this_is_never_executed()


if __name__ == "__main__":
    # package for creating command line interfaces/tools
    import click

    # Click based on function decorators
    @click.command()
    @click.option('--debug', is_flag=True)              # turn on debug mode
    @click.option('--threaded', is_flag=True)           # handle multiple requests concurrently
    @click.argument('HOST', default='0.0.0.0')
    @click.argument('PORT', default=8111, type=int)
    def run(debug, threaded, host, port):
        """
        This function handles command line parameters.
        Run the server using:

            python server.py

        Show the help text using:

            python server.py --help

        """

        HOST, PORT = host, port
        print("running on %s:%d" % (HOST, PORT))
        app.run(host=HOST, port=PORT, debug=debug, threaded=threaded)

run()
