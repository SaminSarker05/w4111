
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
from flask import Flask, request, render_template, g, redirect, Response, session        # g is a namespace object storing global data/context
from datetime import datetime


tmpl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
app = Flask(__name__, template_folder=tmpl_dir)

app.secret_key = 'poopoo'

# database credentials and URI to connect to postgresql database
DATABASE_USERNAME = "ss7373"
DATABASE_PASSWRD = "392982"
DATABASE_HOST = "34.148.223.31"
DATABASEURI = f"postgresql://{DATABASE_USERNAME}:{DATABASE_PASSWRD}@{DATABASE_HOST}/proj1part2"

# creates database engine that knows how to connect to the URI above
engine = create_engine(DATABASEURI)

# example of running queries in your database
with engine.connect() as conn:
    create_table_command = ""


#
# flask middleware
#
@app.before_request
def before_request():
    # make sure user is logged in; otherwise redirect to login page
    exempt = ['login', 'register']
    if 'user_id' not in session and request.endpoint not in exempt:
        print("hereee")
        print(session)
        return redirect('/login')

    try:
        # setup g object before each request to refer to database connection
        g.conn = engine.connect()
    except:
        print("uh oh, problem connecting to database")
        import traceback; traceback.print_exc()
        g.conn = None


@app.teardown_request
def teardown_request(exception):
    try:
        # close connection after each request
        g.conn.close()
    except Exception as e:
        pass


#
# home page: show all coffee shops in database with search bar and preference options
#
@app.route('/')
def index():
    # fetch all store data and use aggregate function to calculate rating
    query = """
                select cs.store_id, store_name, address, open_time, close_time, phone, avg(r.rating) as avg_rating
                from coffeeshop as cs
                join review as r on cs.store_id=r.store_id
                group by cs.store_id, store_name, address, open_time, close_time, phone;
            """
    cursor = g.conn.execute(text(query))

    shops = cursor.fetchall()
    cursor.close()

    # use jinja templates to dynammicaly generate HTML
    context = {}
    context["shops"] = shops

    return render_template("home.html", **context)

#
# search page
#
@app.route('/search', methods=['GET', 'POST'])
def search():
    # if request.method == 'POST':
    menu_item = request.form.get('menu_item')
    amenity = request.form.get('amenity')
    location = request.form.get('location')
    rating = request.form.get('rating')
    latitude = request.form.get('latitude')
    longitude = request.form.get('longitude')
    name_search = request.form.get('name_search')
    open_now = request.form.get('open_now')

    min_price = request.form.get('min_price')
    max_price = request.form.get('max_price')

    # where 1=1 starts chain of predicates on query
    query = """
                select distinct cs.store_id, cs.store_name, cs.address, cs.latitude, cs.longitude, 
                    avg(r.rating) as avg_rating,
                    min(m.price) AS min_price,
                    max(m.price) AS max_price
                from coffeeshop as cs
                join has_menu as hm on cs.store_id=hm.store_id
                join menuitem as m on hm.menu_id=m.menu_id
                join review as r on cs.store_id=r.store_id
                left join has_amenities as ha on cs.store_id=ha.store_id
                left join amenity a on ha.amenity_id=a.amenity_id
                where 1=1
            """

    # case unsensitive searches using ilike
    if name_search:
        query += f" and cs.store_name ilike '%{name_search}%'"
    
    if amenity:
        query += f" and a.amenity_name ilike '%{amenity}%'"
    
    if menu_item:
        query += f" and m.item_name ilike '%{menu_item}%'"
    
    if open_now == 'on':
        current_time = datetime.now().time().strftime('%H:%M:%S')
        query += f" and cs.open_time <= '{current_time}' and cs.close_time > '{current_time}'"

    # add group by clause before rating specification to follow query hierarchy
    query += " group by cs.store_id, cs.store_name, cs.address, cs.latitude, cs.longitude"

    if rating:
        query += f" having avg(r.rating) >= {rating}"
    else:
        query += f" having 1=1"

    if min_price:
        query += f" and min(m.price) >= {min_price}"
    
    if max_price:
        query += f" and max(m.price) <= {max_price}"

    cursor = g.conn.execute(text(query))
    shops = cursor.fetchall()

    context = {}
    context['shops'] = shops
    
    return render_template('search.html', **context)

    # return render_template('search.html')
        


#
# shop detail page: information, reviews, amenities, and menu
# 
@app.route('/shop/<int:store_id>')
def view_shop(store_id):
    print(store_id)

    # fetch store details
    query = f"""
                select cs.store_id, store_name, email, phone, address, open_time, close_time, phone, avg(r.rating) as avg_rating
                from coffeeshop as cs
                join review as r on cs.store_id=r.store_id
                where cs.store_id={store_id}
                group by cs.store_id, store_name, address, open_time, close_time, phone;
            """
    cursor = g.conn.execute(text(query))

    context = {}
    context["store_info"] = cursor.fetchone()

    # fetch customer reviews
    query = f"""
                select c.first_name, r.rating, r.comment, r.review_date
                from customer as c
                join review as r on c.customer_id=r.customer_id
                join coffeeshop as cs on cs.store_id=r.store_id
                where cs.store_id={store_id}
                order by r.rating;
            """
    cursor = g.conn.execute(text(query))

    context["reviews"] = cursor.fetchall()

    # fetch menu items
    query = f"""
                select item_name, price, availability
                from menuitem as mi
                join has_menu as hm on mi.menu_id=hm.menu_id
                join coffeeshop as cs on cs.store_id=hm.store_id
                where cs.store_id={store_id};
            """

    cursor = g.conn.execute(text(query))
    context["menu_items"] = cursor.fetchall()

    # fetch store amenities
    query = f"""
                select amenity_name, description
                from amenity as a
                join has_amenities as ha on a.amenity_id = ha.amenity_id
                join coffeeshop as cs on cs.store_id=ha.store_id
                where cs.store_id={store_id};
            """
        
    cursor = g.conn.execute(text(query))
    context["amenities"] = cursor.fetchall()

    return render_template("shop.html", **context)


#
# function to submit customer review: @app.route('/shop/<int:store_id>')
#
@app.route('/add_review/<int:store_id>', methods=['GET', 'POST'])
def add_review(store_id):
    if request.method == 'POST':

        # fetch id of last review to generate next review_id; since not serial datatype
        query = f"""
                    select max(review_id)
                    from review;
                """
        cursor = g.conn.execute(text(query))
        last_review_id = cursor.fetchone()[0]

        review_id = last_review_id + 1
        customer_id = session.get('user_id')
        store_id = store_id
        comment = request.form.get('comment')
        rating = int(request.form.get('rating'))

        # insert into review table
        query = f"""
                    insert into review(review_id, customer_id, store_id, comment, rating, review_date)
                    values({review_id}, {customer_id}, {store_id}, '{comment}', {rating}, CURRENT_DATE);
                """
        
        g.conn.execute(text(query))
        val = g.conn.commit()

        # insert into store_review table; relation table with meta information for coffee shops
        query = f"""
                    insert into store_review(review_id, store_id)
                    values({review_id}, {store_id});
                """
        g.conn.execute(text(query))
        val = g.conn.commit()

    return redirect(f"/shop/{store_id}")


@app.route('/customer/<int:customer_id>')
def customer_detail(customer_id):

    # fetch user information
    query = f"""
                select *
                from customer as c
                where c.customer_id={customer_id};
            """
    cursor = g.conn.execute(text(query))
    user_info = cursor.fetchone()

    # fetch all store visits of customer
    query = f"""
                select v.visit_id, v.visit_date, v.visit_time, cs.store_name, cs.address
                from visited as v
                join coffeeshop as cs on v.store_id = cs.store_id
                where v.customer_id={customer_id};
            """
    
    cursor = g.conn.execute(text(query))
    visits = cursor.fetchall()

    # calculate total visits
    query = f"""
                select count(visit_id)
                from visited as v
                where v.customer_id={customer_id};
            """
    total_visits = g.conn.execute(text(query)).fetchone()[0]

    # calculate total reviews
    query = f"""
                select count(review_id)
                from customer_review as cr
                join customer as c on c.customer_id=cr.customer_id
                where c.customer_id={customer_id};
            """
    total_reviews = g.conn.execute(text(query)).fetchone()[0]

    # calculate coffee streak
    # a double reference to Visits table, all visits in a consecutive sequence or day streak generate same streak group
    query = f"""
            """
    streak = None
    # another table for # of visits to each shop they have been too

    context = {}
    context['user_info'] = user_info
    context['visits'] = visits
    context['total_reviews'] = total_reviews
    context['total_visits'] = total_visits
    context['streak'] = streak

    return render_template('customer.html', **context)


#
# login page
#
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        print('now here haha')
        return render_template("login.html")

    elif request.method == 'POST':
        email = request.form.get('email')
        print("hahaha", email)

        if not email:
            print('please enter email')
            return render_template("error.html")
        
        # check if user in database, all emails are guarenteed to be unique
        query = f"""
                    select *
                    from customer as c
                    where c.email='{email}'
                """
        
        cursor = g.conn.execute(text(query))
        user = cursor.fetchone()

        if not user:
            context = {}
            context['desc'] = 'User does not exist in database try again!'

            return render_template("login.html", **context)

        # save user information in session
        session['user_id'] = user[0]
        session['user_name'] = user[2]
        session['user_email'] = user[1]
        print('person logged IN: ID, NAME, EMAIL', session['user_id'], session['user_name'], session['user_email'])

        print("going to home page")
        return redirect('/')
    
    return render_template("error.html")

#
# register page
#
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')

        print(email, first_name, last_name)

        # check if email already exists
        query = f"""
                    select *
                    from customer as c
                    where c.email='{email}';
                """
        cursor = g.conn.execute(text(query))
        existing_user = cursor.fetchone()

        context= {}

        # if email/user exists already then ask to retry
        if existing_user:
            context['desc'] = 'email already exists in db, please try again!'
            return render_template('register.html', **context)

        # fetch id of last customer to generate next customer_id; since not serial datatype
        query = f"""
                    select max(customer_id)
                    from customer;
                """
        cursor = g.conn.execute(text(query))
        last_customer_id = cursor.fetchone()[0]

        customer_id = last_customer_id + 1

        # insert new user into customer table
        query = f"""
                    insert into customer(customer_id, email, first_name, last_name)
                    values({customer_id}, '{email}', '{first_name}', '{last_name}');
                """
        g.conn.execute(text(query))

        g.conn.commit()
        context['desc'] = 'registration complete please log in!'
        
        return render_template('register.html', **context)

    elif request.method == 'GET':
        return render_template('register.html')

#
# logout page
#
@app.route('/logout', methods=['GET'])
def logout():
    # clear the user information from the session object
    session.clear()
    session.modified = True

    return redirect('/login')


if __name__ == "__main__":
    # package for creating command line interfaces/tools
    import click

    # click based on function decorators
    @click.command()
    @click.option('--debug', is_flag=True)              # turn on debug mode
    @click.option('--threaded', is_flag=True)           # handle multiple requests concurrently
    @click.argument('HOST', default='0.0.0.0')
    @click.argument('PORT', default=8111, type=int)
    def run(debug, threaded, host, port):
        
        HOST, PORT = host, port
        print("running on %s:%d" % (HOST, PORT))
        app.run(host=HOST, port=PORT, debug=debug, threaded=threaded)

run()
